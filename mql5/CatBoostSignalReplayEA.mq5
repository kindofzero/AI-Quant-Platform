#property strict
#property version   "1.00"
#property description "Replays Python-generated CatBoost trading signals inside the MT5 Strategy Tester"

#include <Trade/Trade.mqh>

input string InpSignalFile          = "CatBoostSignals\\signal_EURUSD_r_M15.csv";
input double InpRiskPerTrade        = 0.01;
input bool   InpUseFixedLot         = false;
input double InpFixedLot            = 0.10;
input double InpATRStopMultiple     = 1.8;
input double InpTakeProfitMultiple  = 2.4;
input int    InpMaxTradesPerDay     = 0;
input double InpMaxDrawdown         = 0.0;
input double InpProfitLockTrigger   = 0.0;
input double InpProfitLockGiveback  = 0.0;
input bool   InpEnableAIExit        = false;
input double InpAIExitCloseThreshold = 0.42;
input double InpAIExitForceCloseThreshold = 0.25;
input double InpAIExitMinProfitATR  = 0.25;
input double InpEntryConfidenceThreshold = 0.10;
input bool   InpSignalOnlyParityMode = true;
input long   InpMagicNumber         = 170017;
input int    InpDeviationPoints     = 20;
input bool   InpCloseOnFlat         = false;

struct SignalRow
  {
   datetime bar_time;
   int      final_signal;
   double   atr;
   double   signal_strength;
   int      regime_code;
   double   ml_probability;
   double   model_confidence;
   double   ai_exit_buy_hold_probability;
   double   ai_exit_sell_hold_probability;
  };

CTrade trade;
SignalRow g_rows[];
int g_row_count = 0;
int g_row_cursor = 0;
datetime g_last_bar_time = 0;
double g_starting_equity = 0.0;
double g_peak_equity = 0.0;
bool g_profit_lock_armed = false;
datetime g_trade_day = 0;
int g_trades_today = 0;

double Clamp(const double value,const double low,const double high)
  {
   return(MathMax(low,MathMin(value,high)));
  }

double NormalizePrice(const double price)
  {
   int digits = (int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
   if(digits < 0)
      digits = _Digits;
   return(NormalizeDouble(price,digits));
  }

bool LoadSignals()
  {
   int handle = FileOpen(InpSignalFile,FILE_READ|FILE_CSV|FILE_ANSI|FILE_COMMON,",");
   if(handle == INVALID_HANDLE)
     {
      PrintFormat("SignalReplayEA: failed to open %s error=%d",InpSignalFile,GetLastError());
      return(false);
     }

   ArrayResize(g_rows,0);
   while(!FileIsEnding(handle))
     {
      string time_text = FileReadString(handle);
      if(time_text == "")
         break;

      if(time_text == "time_epoch")
        {
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         FileReadString(handle);
         continue;
        }

      SignalRow row;
      row.bar_time = (datetime)StringToInteger(time_text);
      row.final_signal = (int)StringToInteger(FileReadString(handle));
      row.atr = StringToDouble(FileReadString(handle));
      row.signal_strength = StringToDouble(FileReadString(handle));
      row.regime_code = (int)StringToInteger(FileReadString(handle));
      row.ml_probability = StringToDouble(FileReadString(handle));
      row.model_confidence = StringToDouble(FileReadString(handle));
      row.ai_exit_buy_hold_probability = StringToDouble(FileReadString(handle));
      row.ai_exit_sell_hold_probability = StringToDouble(FileReadString(handle));

      int next_index = ArraySize(g_rows);
      ArrayResize(g_rows,next_index + 1);
      g_rows[next_index] = row;
     }
   FileClose(handle);

   g_row_count = ArraySize(g_rows);
   g_row_cursor = 0;
   PrintFormat("SignalReplayEA: loaded %d signal rows from %s",g_row_count,InpSignalFile);
   return(g_row_count > 0);
  }

bool FindRowByTime(const datetime bar_time,SignalRow &row)
  {
   while(g_row_cursor < g_row_count && g_rows[g_row_cursor].bar_time < bar_time)
      g_row_cursor++;
   if(g_row_cursor < g_row_count && g_rows[g_row_cursor].bar_time == bar_time)
     {
      row = g_rows[g_row_cursor];
      return(true);
     }
   return(false);
  }

double InitialStop(const int side,const double entry_price,const double atr_value,const int regime_code)
  {
   double stop_multiple = InpATRStopMultiple * (regime_code == 2 ? 1.2 : 1.0);
   double stop_distance = atr_value * stop_multiple;
   if(side > 0)
      return(NormalizePrice(entry_price - stop_distance));
   return(NormalizePrice(entry_price + stop_distance));
  }

double InitialTakeProfit(const int side,const double entry_price,const double atr_value,const int regime_code)
  {
   double tp_multiple = InpTakeProfitMultiple;
   if(regime_code == 1)
      tp_multiple *= 1.15;
   else if(regime_code == -1)
      tp_multiple *= 0.9;
   double tp_distance = atr_value * tp_multiple;
   if(side > 0)
      return(NormalizePrice(entry_price + tp_distance));
   return(NormalizePrice(entry_price - tp_distance));
  }

double TrailingStop(const int side,const double entry_price,const double market_price,const double current_sl,const double atr_value)
  {
   if(atr_value <= 0.0)
      return(current_sl);
   if(side > 0)
     {
      double breakeven = (market_price - entry_price > atr_value ? entry_price : current_sl);
      double candidate = market_price - 1.25 * atr_value;
      return(NormalizePrice(MathMax(current_sl,MathMax(breakeven,candidate))));
     }
   double breakeven = (entry_price - market_price > atr_value ? entry_price : current_sl);
   double candidate = market_price + 1.25 * atr_value;
   if(current_sl == 0.0)
      return(NormalizePrice(MathMin(breakeven,candidate)));
   return(NormalizePrice(MathMin(current_sl,MathMin(breakeven,candidate))));
  }

double DynamicTakeProfit(const int side,const double market_price,const double entry_price,const double current_tp,const double atr_value,const int regime_code,const double signal_strength)
  {
   if(atr_value <= 0.0)
      return(current_tp);
   double extension = (regime_code == 1 ? 2.6 : 1.8);
   extension *= 1.0 + MathMin(MathAbs(signal_strength),1.0) * 0.35;
   double candidate = market_price + side * atr_value * extension;
   if(current_tp == 0.0)
      return(NormalizePrice(candidate));
   if(side > 0)
     {
      double baseline = MathMax(entry_price + atr_value,current_tp);
      return(NormalizePrice(MathMax(baseline,candidate)));
     }
   double baseline = MathMin(entry_price - atr_value,current_tp);
   return(NormalizePrice(MathMin(baseline,candidate)));
  }

double NormalizeVolume(const double requested_volume)
  {
   double volume_step = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double volume_min = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double volume_max = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   if(volume_step <= 0.0)
      volume_step = 0.01;
   if(volume_min <= 0.0)
      volume_min = volume_step;
   if(volume_max <= 0.0)
      volume_max = requested_volume;
   double stepped = MathFloor(requested_volume / volume_step) * volume_step;
   double clamped = MathMin(MathMax(stepped,volume_min),volume_max);
   return(NormalizeDouble(clamped,2));
  }

double MarginSafeVolume(const int side,const double entry_price,const double requested_volume)
  {
   double volume_step = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double volume_min = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   if(volume_step <= 0.0)
      volume_step = 0.01;
   if(volume_min <= 0.0)
      volume_min = volume_step;

   double volume = NormalizeVolume(requested_volume);
   double free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   ENUM_ORDER_TYPE order_type = (side > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL);
   while(volume >= volume_min)
     {
      double margin = 0.0;
      if(!OrderCalcMargin(order_type,_Symbol,volume,entry_price,margin))
         return(volume);
      if(margin <= free_margin * 0.95)
        {
         if(volume < NormalizeVolume(requested_volume))
            PrintFormat("SignalReplayEA: fixed lot reduced from %.2f to %.2f because required margin %.2f exceeded free margin %.2f",
                        NormalizeVolume(requested_volume),volume,margin,free_margin);
         return(NormalizeDouble(volume,2));
        }
      volume = NormalizeDouble(volume - volume_step,2);
     }
   PrintFormat("SignalReplayEA: entry skipped because minimum lot %.2f exceeds free margin %.2f",volume_min,free_margin);
   return(0.0);
  }

double CalculateVolume(const int side,const double entry_price,const double stop_loss)
  {
   if(InpUseFixedLot)
      return(MarginSafeVolume(side,entry_price,InpFixedLot));

   double risk_amount = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiskPerTrade;
   double stop_distance = MathAbs(entry_price - stop_loss);
   if(stop_distance <= 0.0)
      return(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN));

   double tick_size = SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   double tick_value = SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE);
   if(tick_size <= 0.0)
      tick_size = SymbolInfoDouble(_Symbol,SYMBOL_POINT);
   if(tick_value <= 0.0)
     {
      double contract_size = SymbolInfoDouble(_Symbol,SYMBOL_TRADE_CONTRACT_SIZE);
      tick_value = contract_size * tick_size;
     }
   if(tick_size <= 0.0 || tick_value <= 0.0)
      return(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN));

   double value_per_price_unit = tick_value / tick_size;
   double loss_per_lot = stop_distance * value_per_price_unit;
   if(loss_per_lot <= 0.0)
      return(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN));

   double raw_volume = risk_amount / loss_per_lot;
   return(MarginSafeVolume(side,entry_price,raw_volume));
  }

bool CurrentPosition(const long magic,ulong &ticket,int &side,double &entry_price,double &sl,double &tp)
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong pos_ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(pos_ticket))
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      if((long)PositionGetInteger(POSITION_MAGIC) != magic)
         continue;

      ticket = pos_ticket;
      side = ((int)PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1);
      entry_price = PositionGetDouble(POSITION_PRICE_OPEN);
      sl = PositionGetDouble(POSITION_SL);
      tp = PositionGetDouble(POSITION_TP);
      return(true);
     }
  return(false);
  }

void UpdateEquityProtection()
  {
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(g_starting_equity <= 0.0 && equity > 0.0)
      g_starting_equity = equity;
   if(g_peak_equity <= 0.0)
      g_peak_equity = g_starting_equity;
   g_peak_equity = MathMax(g_peak_equity,MathMax(equity,g_starting_equity));

   if(InpProfitLockTrigger > 0.0 && InpProfitLockGiveback > 0.0 && g_starting_equity > 0.0)
     {
      double peak_profit = g_peak_equity - g_starting_equity;
      double trigger_profit = g_starting_equity * InpProfitLockTrigger;
      if(peak_profit >= trigger_profit && trigger_profit > 0.0)
         g_profit_lock_armed = true;
     }
  }

bool EntryProtectionBlocked(string &reason)
  {
   UpdateEquityProtection();
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(InpMaxDrawdown > 0.0 && g_peak_equity > 0.0)
     {
      double drawdown = (g_peak_equity - equity) / g_peak_equity;
      if(drawdown >= InpMaxDrawdown)
        {
         reason = StringFormat("Max drawdown reached: %.2f%%",drawdown * 100.0);
         return(true);
        }
     }
   if(InpProfitLockTrigger > 0.0 && InpProfitLockGiveback > 0.0 && g_profit_lock_armed && g_starting_equity > 0.0)
     {
      double peak_profit = g_peak_equity - g_starting_equity;
      if(peak_profit > 0.0)
        {
         double current_profit = equity - g_starting_equity;
         double giveback = (peak_profit - current_profit) / peak_profit;
         if(giveback >= InpProfitLockGiveback)
           {
            reason = StringFormat(
                     "Profit lock hit: gave back %.2f%% after peak profit %.2f%%",
                     giveback * 100.0,
                     (peak_profit / g_starting_equity) * 100.0
                     );
            return(true);
           }
        }
     }
   reason = "";
   return(false);
  }

datetime TradingDay(const datetime timestamp_value)
  {
   MqlDateTime parts;
   TimeToStruct(timestamp_value,parts);
   parts.hour = 0;
   parts.min = 0;
   parts.sec = 0;
   return(StructToTime(parts));
  }

void ManageSignal(const SignalRow &row)
  {
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol,tick))
      return;

   ulong ticket = 0;
   int position_side = 0;
   double entry_price = 0.0;
   double current_sl = 0.0;
   double current_tp = 0.0;
   bool has_position = CurrentPosition(InpMagicNumber,ticket,position_side,entry_price,current_sl,current_tp);

   if(has_position)
     {
      if(row.final_signal != 0 && row.final_signal != position_side)
        {
         if(trade.PositionClose(ticket))
            PrintFormat("SignalReplayEA: closed position %I64u on signal flip",ticket);
         else
            return;
         if(!InpSignalOnlyParityMode)
            return;
         has_position = false;
        }
      if(InpCloseOnFlat && row.final_signal == 0)
        {
         if(trade.PositionClose(ticket))
            PrintFormat("SignalReplayEA: closed position %I64u on flat signal",ticket);
         return;
        }
      if(InpSignalOnlyParityMode)
         return;

      double market_price = (position_side > 0 ? tick.bid : tick.ask);
      if(InpEnableAIExit)
        {
         double hold_probability = (position_side > 0 ? row.ai_exit_buy_hold_probability : row.ai_exit_sell_hold_probability);
         double atr_value = MathMax(row.atr,_Point);
         double profit_atr = MathAbs(market_price - entry_price) / atr_value;
         if(hold_probability < InpAIExitCloseThreshold &&
            (profit_atr >= InpAIExitMinProfitATR || hold_probability < InpAIExitForceCloseThreshold || row.final_signal == 0))
           {
            if(trade.PositionClose(ticket))
               PrintFormat("SignalReplayEA: closed position %I64u on AI exit hold=%.3f profitATR=%.3f",ticket,hold_probability,profit_atr);
            return;
           }
        }
      double new_sl = TrailingStop(position_side,entry_price,market_price,current_sl,row.atr);
      double new_tp = DynamicTakeProfit(position_side,market_price,entry_price,current_tp,row.atr,row.regime_code,row.signal_strength);
      double point = SymbolInfoDouble(_Symbol,SYMBOL_POINT);
      if(MathAbs(new_sl - current_sl) > point * 3 || MathAbs(new_tp - current_tp) > point * 3)
        {
         if(trade.PositionModify(_Symbol,new_sl,new_tp))
            PrintFormat("SignalReplayEA: modified SL/TP for %I64u sl=%.5f tp=%.5f",ticket,new_sl,new_tp);
        }
      return;
     }

   if(row.final_signal == 0 || row.atr <= 0.0)
      return;
   if(!InpSignalOnlyParityMode && row.model_confidence < InpEntryConfidenceThreshold)
      return;

   string protection_reason = "";
   if(!InpSignalOnlyParityMode && EntryProtectionBlocked(protection_reason))
     {
      PrintFormat("SignalReplayEA: entry blocked: %s",protection_reason);
      return;
     }

   datetime row_day = TradingDay(row.bar_time);
   if(g_trade_day != row_day)
     {
      g_trade_day = row_day;
      g_trades_today = 0;
     }
   if(!InpSignalOnlyParityMode && InpMaxTradesPerDay > 0 && g_trades_today >= InpMaxTradesPerDay)
     {
      PrintFormat("SignalReplayEA: entry blocked: daily trade cap reached (%d)",InpMaxTradesPerDay);
      return;
     }

   int side = row.final_signal;
   double market_price = (side > 0 ? tick.ask : tick.bid);
   double stop_loss = InitialStop(side,market_price,row.atr,row.regime_code);
   double take_profit = InitialTakeProfit(side,market_price,row.atr,row.regime_code);
   double volume = CalculateVolume(side,market_price,stop_loss);
   if(volume <= 0.0)
      return;

   double order_stop_loss = InpSignalOnlyParityMode ? 0.0 : stop_loss;
   double order_take_profit = InpSignalOnlyParityMode ? 0.0 : take_profit;

   bool opened = (side > 0)
                 ? trade.Buy(volume,_Symbol,0.0,order_stop_loss,order_take_profit,"CatBoostReplay|BUY")
                 : trade.Sell(volume,_Symbol,0.0,order_stop_loss,order_take_profit,"CatBoostReplay|SELL");
   if(opened)
     {
      g_trades_today++;
      PrintFormat("SignalReplayEA: opened %s volume=%.2f sl=%.5f tp=%.5f prob=%.3f",side > 0 ? "BUY" : "SELL",volume,stop_loss,take_profit,row.ml_probability);
     }
  }

int OnInit()
  {
   trade.SetExpertMagicNumber(InpMagicNumber);
   trade.SetDeviationInPoints(InpDeviationPoints);
   g_starting_equity = AccountInfoDouble(ACCOUNT_BALANCE);
   g_peak_equity = g_starting_equity;
   g_profit_lock_armed = false;
   g_trade_day = 0;
   g_trades_today = 0;
   if(!LoadSignals())
      return(INIT_FAILED);
   return(INIT_SUCCEEDED);
  }

void OnTick()
  {
   datetime current_bar = iTime(_Symbol,_Period,0);
   if(current_bar == 0 || current_bar == g_last_bar_time)
      return;
   g_last_bar_time = current_bar;

   datetime closed_bar = iTime(_Symbol,_Period,1);
   if(closed_bar == 0)
      return;

   SignalRow row;
   if(!FindRowByTime(closed_bar,row))
      return;
   ManageSignal(row);
  }
