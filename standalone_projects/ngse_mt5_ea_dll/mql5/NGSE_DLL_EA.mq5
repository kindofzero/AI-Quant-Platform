#property strict
#property version   "1.010"
#property description "Standalone NGSE MT5 EA prototype that calls ngse_bridge.dll"

#include <Trade/Trade.mqh>

#import "ngse_bridge.dll"
int NgseVersion();
int NgseLoadModel(string model_path);
int NgseGetLastErrorCode();
int NgsePredict(
   double open0,
   double high0,
   double low0,
   double close0,
   double volume0,
   double open1,
   double high1,
   double low1,
   double close1,
   double atr,
   double spread_points,
   double &out_buy_probability,
   double &out_sell_probability,
   double &out_hold_probability,
   double &out_confidence,
   double &out_sl_atr_multiple,
   double &out_tp_atr_multiple
);
#import

input string          InpModelPackagePath = "D:\\MT5_robot\\017_CatBoost\\standalone_projects\\ngse_mt5_ea_dll\\model_package\\ngse_btcusd_m15.json";
input ENUM_TIMEFRAMES InpSignalTimeframe  = PERIOD_M15;
input double          InpRiskPerTrade     = 0.03;
input bool            InpUseFixedLot      = false;
input double          InpFixedLot         = 0.01;
input int             InpATRPeriod        = 14;
input int             InpMaxSpreadPoints  = 2500;
input long            InpMagicNumber      = 170807;
input int             InpDeviationPoints  = 30;
input bool            InpCloseOpposite    = true;
input bool            InpOnePositionOnly  = true;

CTrade trade;
int g_atr_handle = INVALID_HANDLE;
datetime g_last_bar_time = 0;

double NormalizePrice(const double price)
{
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   if(digits <= 0)
      digits = _Digits;
   return NormalizeDouble(price, digits);
}

double NormalizeVolume(double volume)
{
   double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(step <= 0.0)
      step = 0.01;
   volume = MathMax(min_volume, MathMin(max_volume, volume));
   volume = MathFloor(volume / step) * step;
   return NormalizeDouble(volume, 2);
}

double LotFromRisk(const double stop_distance)
{
   if(InpUseFixedLot)
      return NormalizeVolume(InpFixedLot);

   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   double risk_money = equity * MathMax(0.0, InpRiskPerTrade);
   double tick_size = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tick_value = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   if(stop_distance <= 0.0 || tick_size <= 0.0 || tick_value <= 0.0 || risk_money <= 0.0)
      return NormalizeVolume(InpFixedLot);

   double loss_per_lot = (stop_distance / tick_size) * tick_value;
   if(loss_per_lot <= 0.0)
      return NormalizeVolume(InpFixedLot);

   return NormalizeVolume(risk_money / loss_per_lot);
}

bool FindOwnPosition(ulong &ticket, long &type)
{
   ticket = 0;
   type = -1;
   for(int i = PositionsTotal() - 1; i >= 0; --i)
   {
      ulong pos_ticket = PositionGetTicket(i);
      if(pos_ticket == 0)
         continue;
      if(!PositionSelectByTicket(pos_ticket))
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      if((long)PositionGetInteger(POSITION_MAGIC) != InpMagicNumber)
         continue;
      ticket = pos_ticket;
      type = (long)PositionGetInteger(POSITION_TYPE);
      return true;
   }
   return false;
}

bool GetClosedBars(MqlRates &bar0, MqlRates &bar1)
{
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, InpSignalTimeframe, 1, 2, rates);
   if(copied < 2)
   {
      PrintFormat("NGSE_DLL_EA: CopyRates failed, copied=%d err=%d", copied, GetLastError());
      return false;
   }
   bar0 = rates[0];
   bar1 = rates[1];
   return true;
}

bool GetATR(double &atr)
{
   atr = 0.0;
   double buffer[];
   ArraySetAsSeries(buffer, true);
   int copied = CopyBuffer(g_atr_handle, 0, 1, 1, buffer);
   if(copied < 1)
   {
      PrintFormat("NGSE_DLL_EA: CopyBuffer ATR failed, copied=%d err=%d", copied, GetLastError());
      return false;
   }
   atr = buffer[0];
   return atr > 0.0;
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagicNumber);
   trade.SetDeviationInPoints(InpDeviationPoints);

   int version = NgseVersion();
   PrintFormat("NGSE_DLL_EA: DLL version=%d", version);

   int loaded = NgseLoadModel(InpModelPackagePath);
   if(loaded != 1)
   {
      PrintFormat("NGSE_DLL_EA: cannot load model package, dll_error=%d path=%s", NgseGetLastErrorCode(), InpModelPackagePath);
      return INIT_FAILED;
   }

   g_atr_handle = iATR(_Symbol, InpSignalTimeframe, InpATRPeriod);
   if(g_atr_handle == INVALID_HANDLE)
   {
      PrintFormat("NGSE_DLL_EA: iATR failed err=%d", GetLastError());
      return INIT_FAILED;
   }

   Print("NGSE_DLL_EA: initialized. This is a standalone DLL prototype, not the main Python bot.");
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_atr_handle != INVALID_HANDLE)
      IndicatorRelease(g_atr_handle);
}

void OnTick()
{
   MqlRates bar0;
   MqlRates bar1;
   if(!GetClosedBars(bar0, bar1))
      return;

   if(bar0.time == g_last_bar_time)
      return;
   g_last_bar_time = bar0.time;

   double spread_points = (double)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(spread_points > InpMaxSpreadPoints)
   {
      PrintFormat("NGSE_DLL_EA: skip high spread %.1f", spread_points);
      return;
   }

   double atr = 0.0;
   if(!GetATR(atr))
      return;

   double buy_probability = 0.0;
   double sell_probability = 0.0;
   double hold_probability = 0.0;
   double confidence = 0.0;
   double sl_atr_multiple = 1.8;
   double tp_atr_multiple = 2.4;

   int signal = NgsePredict(
      bar0.open,
      bar0.high,
      bar0.low,
      bar0.close,
      (double)bar0.tick_volume,
      bar1.open,
      bar1.high,
      bar1.low,
      bar1.close,
      atr,
      spread_points,
      buy_probability,
      sell_probability,
      hold_probability,
      confidence,
      sl_atr_multiple,
      tp_atr_multiple
   );

   PrintFormat(
      "NGSE_DLL_EA: %s signal=%d buy=%.4f sell=%.4f hold=%.4f conf=%.4f atr=%.5f",
      TimeToString(bar0.time, TIME_DATE | TIME_MINUTES),
      signal,
      buy_probability,
      sell_probability,
      hold_probability,
      confidence,
      atr
   );

   if(signal == 0)
      return;

   ulong ticket = 0;
   long pos_type = -1;
   bool has_pos = FindOwnPosition(ticket, pos_type);
   if(has_pos && InpOnePositionOnly)
   {
      if((signal > 0 && pos_type == POSITION_TYPE_BUY) || (signal < 0 && pos_type == POSITION_TYPE_SELL))
         return;
      if(InpCloseOpposite)
         trade.PositionClose(ticket);
      else
         return;
   }

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double stop_distance = MathMax(atr * sl_atr_multiple, SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point);
   double take_distance = MathMax(atr * tp_atr_multiple, stop_distance);
   double lot = LotFromRisk(stop_distance);

   if(lot <= 0.0)
   {
      Print("NGSE_DLL_EA: calculated lot is zero, skip.");
      return;
   }

   if(signal > 0)
   {
      double sl = NormalizePrice(ask - stop_distance);
      double tp = NormalizePrice(ask + take_distance);
      trade.Buy(lot, _Symbol, ask, sl, tp, "NGSE DLL BUY");
   }
   else if(signal < 0)
   {
      double sl = NormalizePrice(bid + stop_distance);
      double tp = NormalizePrice(bid - take_distance);
      trade.Sell(lot, _Symbol, bid, sl, tp, "NGSE DLL SELL");
   }
}
