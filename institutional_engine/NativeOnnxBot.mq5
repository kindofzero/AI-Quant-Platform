//+------------------------------------------------------------------+
//|                                                NativeOnnxBot.mq5 |
//|                         Native institutional MT5 ONNX execution  |
//|                  No ZMQ, no sockets, no Docker, no sidecar AI    |
//+------------------------------------------------------------------+
#property copyright "Zero Master"
#property link      ""
#property version   "1.10"
#property strict

#include <Trade/Trade.mqh>

#resource "\\Files\\mt5_trading_model_current.onnx" as uchar ExtModel[]

input string InpModelFile = "mt5_trading_model_current.onnx";
input string InpRiskStateFile = "risk_state.json";
input double InpMlProbabilityThreshold = 0.68;
input double InpEntryConfidenceThreshold = 0.35;
input int    InpMaxTradesPerDay = 3;
input int    InpMaxSpreadPoints = 60;
input bool   InpUseCommonFiles = false;
input bool   InpUseEmbeddedModel = true;
input bool   InpDryRun = true;
input long   InpMagicNumber = 20260616;
input double InpBaseLot = 0.01;
input double InpStopAtrMultiple = 1.40;
input double InpTakeProfitAtrMultiple = 2.25;
input int    InpMaxPositionsPerSymbol = 1;
input bool   InpEntryOnNewBarOnly = true;
input bool   InpAiExitEnabled = true;
input double InpProfitLockTrigger = 0.10;
input double InpProfitLockGiveback = 0.04;
input bool   InpCloseOnModelReversal = true;
input int    InpEmergencySpreadMultiplier = 2;
input int    InpMaxRiskStateAgeMinutes = 180;
input bool   InpLogRiskFallbackOnce = true;
input double InpMaxDailyRealizedLoss = 5.00;
input int    InpMinHoldMinutesBeforeReversalExit = 30;

CTrade g_trade;
long  g_onnx_handle = INVALID_HANDLE;
float g_features[10];
float g_probabilities[3];
int   g_trades_today = 0;
int   g_trade_day_of_year = -1;
datetime g_last_entry_bar_time = 0;
bool  g_risk_fallback_logged = false;

// Native feature contract v1:
// 0 close_0, 1 close_1, 2 close_2, 3 close_3, 4 close_4,
// 5 return_1, 6 range_0, 7 body_0, 8 spread_points, 9 atr_proxy_5

int FileFlags()
  {
   if(InpUseCommonFiles)
      return(FILE_COMMON);
   return(0);
  }

void ResetDailyCounterIfNeeded()
  {
   MqlDateTime now_time;
   TimeToStruct(TimeCurrent(), now_time);
   if(g_trade_day_of_year != now_time.day_of_year)
     {
      g_trade_day_of_year = now_time.day_of_year;
      g_trades_today = 0;
     }
  }

bool IsNewEntryBar()
  {
   if(!InpEntryOnNewBarOnly)
      return(true);

   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, _Period, 0, 1, rates);
   if(copied < 1)
      return(false);

   if(rates[0].time == g_last_entry_bar_time)
      return(false);

   g_last_entry_bar_time = rates[0].time;
   return(true);
  }

bool ParseRiskMultiplier(const string text, double &multiplier)
  {
   int key_pos = StringFind(text, "risk_multiplier");
   if(key_pos < 0)
      return(false);

   int colon_pos = StringFind(text, ":", key_pos);
   if(colon_pos < 0)
      return(false);

   int start_pos = colon_pos + 1;
   while(start_pos < StringLen(text))
     {
      ushort ch = StringGetCharacter(text, start_pos);
      if(ch != ' ' && ch != '\t' && ch != '\r' && ch != '\n')
         break;
      start_pos++;
     }

   int end_pos = start_pos;
   while(end_pos < StringLen(text))
     {
      ushort ch = StringGetCharacter(text, end_pos);
      bool numeric = ((ch >= '0' && ch <= '9') || ch == '.' || ch == '-');
      if(!numeric)
         break;
      end_pos++;
     }

   if(end_pos <= start_pos)
      return(false);

   string value = StringSubstr(text, start_pos, end_pos - start_pos);
   multiplier = StringToDouble(value);
   return(true);
  }

bool ReadRiskMultiplier(double &risk_multiplier)
  {
   risk_multiplier = 0.25;
   int handle = FileOpen(InpRiskStateFile, FILE_READ | FILE_TXT | FileFlags());
   if(handle == INVALID_HANDLE)
     {
      bool is_tester = (bool)MQLInfoInteger(MQL_TESTER);
      if(!is_tester || !InpLogRiskFallbackOnce || !g_risk_fallback_logged)
        {
         Print("Risk state missing. Conservative fallback risk multiplier = ", risk_multiplier);
         g_risk_fallback_logged = true;
        }
      return(true);
     }

   datetime modified_time = (datetime)FileGetInteger(handle, FILE_MODIFY_DATE);
   if(InpMaxRiskStateAgeMinutes > 0 && modified_time > 0)
     {
      int age_seconds = (int)(TimeCurrent() - modified_time);
      if(age_seconds > InpMaxRiskStateAgeMinutes * 60)
        {
         FileClose(handle);
         Print("Risk state stale. age_seconds=", age_seconds, " max_minutes=", InpMaxRiskStateAgeMinutes, ". Blocking new entries.");
         risk_multiplier = 0.0;
         return(false);
        }
     }

   string text = "";
   while(!FileIsEnding(handle))
      text += FileReadString(handle);
   FileClose(handle);

   double parsed = 0.0;
   if(!ParseRiskMultiplier(text, parsed))
     {
      Print("Risk state malformed. Blocking new entries.");
      risk_multiplier = 0.0;
      return(false);
     }

   if(parsed < 0.0 || parsed > 1.0)
     {
      Print("Risk multiplier out of bounds: ", parsed, ". Blocking new entries.");
      risk_multiplier = 0.0;
      return(false);
     }

   risk_multiplier = parsed;
   return(risk_multiplier > 0.0);
  }

bool BuildFeatures()
  {
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, _Period, 0, 6, rates);
   if(copied < 6)
     {
      Print("Not enough bars for native feature vector. copied=", copied);
      return(false);
     }

   double close0 = rates[0].close;
   double close1 = rates[1].close;
   if(close1 == 0.0)
      return(false);

   double atr_proxy = 0.0;
   for(int i = 0; i < 5; i++)
      atr_proxy += MathAbs(rates[i].high - rates[i].low);
   atr_proxy /= 5.0;

   g_features[0] = (float)rates[0].close;
   g_features[1] = (float)rates[1].close;
   g_features[2] = (float)rates[2].close;
   g_features[3] = (float)rates[3].close;
   g_features[4] = (float)rates[4].close;
   g_features[5] = (float)((close0 - close1) / close1);
   g_features[6] = (float)MathAbs(rates[0].high - rates[0].low);
   g_features[7] = (float)MathAbs(rates[0].close - rates[0].open);
   g_features[8] = (float)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   g_features[9] = (float)atr_proxy;
   return(true);
  }

double NormalizeVolume(const double requested_volume)
  {
   double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(step <= 0.0)
      step = 0.01;

   double volume = MathMax(min_volume, MathMin(max_volume, requested_volume));
   volume = min_volume + MathFloor((volume - min_volume) / step + 0.0000001) * step;
   volume = MathMax(min_volume, MathMin(max_volume, volume));
   return(NormalizeDouble(volume, 2));
  }

int CountOpenPositionsForSymbol()
  {
   int count = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if(!PositionSelectByTicket(ticket))
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      if((long)PositionGetInteger(POSITION_MAGIC) != InpMagicNumber)
         continue;
      count++;
     }
   return(count);
  }

bool PositionGateAllowed()
  {
   int current_positions = CountOpenPositionsForSymbol();
   if(current_positions >= InpMaxPositionsPerSymbol)
     {
      Print("Position gate blocked entry. positions=", current_positions, " max=", InpMaxPositionsPerSymbol);
      return(false);
     }
   return(true);
  }

bool PlaceNativeTrade(const bool is_buy, const double probability, const double risk_multiplier)
  {
   if(!PositionGateAllowed())
      return(false);

   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   long stops_level = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   double min_stop_distance = MathMax((double)stops_level * point, 10.0 * point);
   double atr_proxy = MathMax((double)g_features[9], min_stop_distance);
   double stop_distance = MathMax(atr_proxy * InpStopAtrMultiple, min_stop_distance);
   double take_distance = MathMax(atr_proxy * InpTakeProfitAtrMultiple, min_stop_distance);
   double volume = NormalizeVolume(InpBaseLot * risk_multiplier);

   if(volume <= 0.0)
     {
      Print("Volume gate blocked entry. volume=", volume);
      return(false);
     }

   g_trade.SetExpertMagicNumber(InpMagicNumber);
   g_trade.SetDeviationInPoints(20);
   g_trade.SetTypeFillingBySymbol(_Symbol);

   bool ok = false;
   if(is_buy)
     {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double sl = NormalizeDouble(ask - stop_distance, digits);
      double tp = NormalizeDouble(ask + take_distance, digits);
      ok = g_trade.Buy(volume, _Symbol, 0.0, sl, tp, "NativeONNX BUY");
     }
   else
     {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double sl = NormalizeDouble(bid + stop_distance, digits);
      double tp = NormalizeDouble(bid - take_distance, digits);
      ok = g_trade.Sell(volume, _Symbol, 0.0, sl, tp, "NativeONNX SELL");
     }

   if(!ok)
     {
      Print("Order send failed. retcode=", g_trade.ResultRetcode(), " desc=", g_trade.ResultRetcodeDescription());
      return(false);
     }

   Print("Order sent. ticket=", g_trade.ResultOrder(), " volume=", volume, " probability=", probability, " risk=", risk_multiplier);
   return(true);
  }

double GetTodayRealizedPnl()
  {
   MqlDateTime now_time;
   TimeToStruct(TimeCurrent(), now_time);
   now_time.hour = 0;
   now_time.min = 0;
   now_time.sec = 0;
   datetime day_start = StructToTime(now_time);
   if(!HistorySelect(day_start, TimeCurrent()))
      return(0.0);

   double pnl = 0.0;
   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
     {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket == 0)
         continue;
      if(HistoryDealGetString(ticket, DEAL_SYMBOL) != _Symbol)
         continue;
      if((long)HistoryDealGetInteger(ticket, DEAL_MAGIC) != InpMagicNumber)
         continue;
      long entry = HistoryDealGetInteger(ticket, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_INOUT && entry != DEAL_ENTRY_OUT_BY)
         continue;
      pnl += HistoryDealGetDouble(ticket, DEAL_PROFIT);
      pnl += HistoryDealGetDouble(ticket, DEAL_SWAP);
      pnl += HistoryDealGetDouble(ticket, DEAL_COMMISSION);
     }
   return(pnl);
  }

bool DailyLossGateAllowed()
  {
   if(InpMaxDailyRealizedLoss <= 0.0)
      return(true);

   double today_pnl = GetTodayRealizedPnl();
   if(today_pnl <= -InpMaxDailyRealizedLoss)
     {
      Print("Daily realized loss gate blocked entry. pnl=", today_pnl, " max_loss=", InpMaxDailyRealizedLoss);
      return(false);
     }
   return(true);
  }

bool ManageOpenPositions(const double buy_prob, const double hold_prob, const double sell_prob)
  {
   if(!InpAiExitEnabled)
      return(false);

   bool block_new_entries = false;
   long spread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   bool emergency_spread = (spread > (long)(InpMaxSpreadPoints * MathMax(InpEmergencySpreadMultiplier, 1)));
   double threshold = MathMax(InpMlProbabilityThreshold, 0.68);
   double confidence_gap = InpEntryConfidenceThreshold;
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   long stops_level = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   double min_stop_distance = MathMax((double)stops_level * point, 10.0 * point);
   double atr_proxy = MathMax((double)g_features[9], min_stop_distance);
   double trigger_distance = MathMax(atr_proxy * InpTakeProfitAtrMultiple * InpProfitLockTrigger, min_stop_distance);
   double giveback_distance = MathMax(atr_proxy * InpTakeProfitAtrMultiple * InpProfitLockGiveback, min_stop_distance);

   g_trade.SetExpertMagicNumber(InpMagicNumber);
   g_trade.SetDeviationInPoints(20);
   g_trade.SetTypeFillingBySymbol(_Symbol);

   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if(!PositionSelectByTicket(ticket))
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      if((long)PositionGetInteger(POSITION_MAGIC) != InpMagicNumber)
         continue;

      long position_type = PositionGetInteger(POSITION_TYPE);
      double open_price = PositionGetDouble(POSITION_PRICE_OPEN);
      double old_sl = PositionGetDouble(POSITION_SL);
      double old_tp = PositionGetDouble(POSITION_TP);
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);

      if(emergency_spread)
        {
         Print("AI Exit emergency spread close. spread=", spread);
         g_trade.PositionClose(ticket);
         block_new_entries = true;
         continue;
        }

      bool reversal = false;
      if(InpCloseOnModelReversal && position_type == POSITION_TYPE_BUY)
         reversal = (sell_prob >= threshold && (sell_prob - hold_prob) >= confidence_gap);
      if(InpCloseOnModelReversal && position_type == POSITION_TYPE_SELL)
         reversal = (buy_prob >= threshold && (buy_prob - hold_prob) >= confidence_gap);

      if(reversal)
        {
         datetime open_time = (datetime)PositionGetInteger(POSITION_TIME);
         int hold_seconds = (int)(TimeCurrent() - open_time);
         if(InpMinHoldMinutesBeforeReversalExit > 0 && hold_seconds < InpMinHoldMinutesBeforeReversalExit * 60)
           {
            Print("AI Exit reversal delayed by min hold gate. hold_seconds=", hold_seconds, " min_minutes=", InpMinHoldMinutesBeforeReversalExit);
           }
         else
           {
            Print("AI Exit model reversal close. buy=", buy_prob, " hold=", hold_prob, " sell=", sell_prob);
            g_trade.PositionClose(ticket);
            block_new_entries = true;
            continue;
           }
        }

      if(position_type == POSITION_TYPE_BUY)
        {
         double profit_distance = bid - open_price;
         if(profit_distance >= trigger_distance)
           {
            double new_sl = NormalizeDouble(bid - giveback_distance, digits);
            if(new_sl > old_sl && new_sl < bid - min_stop_distance)
              {
               if(g_trade.PositionModify(_Symbol, new_sl, old_tp))
                  Print("AI Exit profit lock updated BUY SL to ", new_sl);
              }
           }
        }
      else if(position_type == POSITION_TYPE_SELL)
        {
         double profit_distance = open_price - ask;
         if(profit_distance >= trigger_distance)
           {
            double new_sl = NormalizeDouble(ask + giveback_distance, digits);
            if((old_sl == 0.0 || new_sl < old_sl) && new_sl > ask + min_stop_distance)
              {
               if(g_trade.PositionModify(_Symbol, new_sl, old_tp))
                  Print("AI Exit profit lock updated SELL SL to ", new_sl);
              }
           }
        }
     }

   return(block_new_entries);
  }

bool IsSpreadAllowed()
  {
   long spread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread > InpMaxSpreadPoints)
     {
      Print("Spread gate blocked entry. spread=", spread, " max=", InpMaxSpreadPoints);
      return(false);
     }
   return(true);
  }

int OnInit()
  {
   Print("Initializing Native Institutional ONNX Engine...");

   double threshold = MathMax(InpMlProbabilityThreshold, 0.68);
   if(InpMlProbabilityThreshold < 0.68)
      Print("Input probability threshold below protocol minimum. Runtime threshold forced to ", threshold);

   if(InpUseEmbeddedModel)
      g_onnx_handle = OnnxCreateFromBuffer(ExtModel, ONNX_DEFAULT);
   else
      g_onnx_handle = OnnxCreate(InpModelFile, ONNX_DEFAULT);

   if(g_onnx_handle == INVALID_HANDLE)
     {
      Print("Failed to load ONNX model. embedded=", InpUseEmbeddedModel, " file=", InpModelFile, ". EA will not start.");
      return(INIT_FAILED);
     }

   const long input_shape[] = {1, 10};
   if(!OnnxSetInputShape(g_onnx_handle, 0, input_shape))
     {
      Print("Failed to set ONNX input shape [1,10].");
      return(INIT_FAILED);
     }

   const long output_shape[] = {1, 3};
   if(!OnnxSetOutputShape(g_onnx_handle, 0, output_shape))
     {
      Print("Failed to set ONNX output shape [1,3].");
      return(INIT_FAILED);
     }

   ResetDailyCounterIfNeeded();
   Print("Native ONNX Engine initialized. Model=", InpModelFile, " DryRun=", InpDryRun);
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   if(g_onnx_handle != INVALID_HANDLE)
     {
      OnnxRelease(g_onnx_handle);
      g_onnx_handle = INVALID_HANDLE;
      Print("Native ONNX Engine released.");
     }
  }

void OnTick()
  {
   ResetDailyCounterIfNeeded();

   if(g_onnx_handle == INVALID_HANDLE)
      return;

   if(!BuildFeatures())
      return;

   if(!OnnxRun(g_onnx_handle, ONNX_NO_CONVERSION, g_features, g_probabilities))
     {
      Print("ONNX inference failed. Blocking this tick.");
      return;
     }

   double buy_prob = g_probabilities[0];
   double hold_prob = g_probabilities[1];
   double sell_prob = g_probabilities[2];
   double threshold = MathMax(InpMlProbabilityThreshold, 0.68);
   double confidence_gap = InpEntryConfidenceThreshold;

   if(ManageOpenPositions(buy_prob, hold_prob, sell_prob))
      return;

   if(!IsNewEntryBar())
      return;

   if(g_trades_today >= InpMaxTradesPerDay)
      return;

   if(!DailyLossGateAllowed())
      return;

   if(!IsSpreadAllowed())
      return;

   double risk_multiplier = 0.0;
   if(!ReadRiskMultiplier(risk_multiplier))
      return;
   if(risk_multiplier <= 0.0)
      return;

   if(buy_prob >= threshold && (buy_prob - hold_prob) >= confidence_gap)
     {
      Print("SNIPER BUY signal. p_buy=", buy_prob, " p_hold=", hold_prob, " risk=", risk_multiplier);
      if(InpDryRun)
        {
         g_trades_today++;
         return;
        }
      if(PlaceNativeTrade(true, buy_prob, risk_multiplier))
         g_trades_today++;
     }
   else if(sell_prob >= threshold && (sell_prob - hold_prob) >= confidence_gap)
     {
      Print("SNIPER SELL signal. p_sell=", sell_prob, " p_hold=", hold_prob, " risk=", risk_multiplier);
      if(InpDryRun)
        {
         g_trades_today++;
         return;
        }
      if(PlaceNativeTrade(false, sell_prob, risk_multiplier))
         g_trades_today++;
     }
  }
