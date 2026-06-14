#property script_show_inputs

input string InpRequestFile = "history_warmup_request.csv";
input int    InpRetries     = 20;
input int    InpSleepMs     = 500;

ENUM_TIMEFRAMES ParseTimeframe(const string value)
{
   string tf = value;
   StringToUpper(tf);
   if(tf == "M1")  return PERIOD_M1;
   if(tf == "M2")  return PERIOD_M2;
   if(tf == "M3")  return PERIOD_M3;
   if(tf == "M4")  return PERIOD_M4;
   if(tf == "M5")  return PERIOD_M5;
   if(tf == "M6")  return PERIOD_M6;
   if(tf == "M10") return PERIOD_M10;
   if(tf == "M12") return PERIOD_M12;
   if(tf == "M15") return PERIOD_M15;
   if(tf == "M20") return PERIOD_M20;
   if(tf == "M30") return PERIOD_M30;
   if(tf == "H1")  return PERIOD_H1;
   if(tf == "H2")  return PERIOD_H2;
   if(tf == "H3")  return PERIOD_H3;
   if(tf == "H4")  return PERIOD_H4;
   if(tf == "H6")  return PERIOD_H6;
   if(tf == "H8")  return PERIOD_H8;
   if(tf == "H12") return PERIOD_H12;
   if(tf == "D1")  return PERIOD_D1;
   if(tf == "W1")  return PERIOD_W1;
   if(tf == "MN1") return PERIOD_MN1;
   return (ENUM_TIMEFRAMES)StringToInteger(tf);
}

int ChunkDays(const ENUM_TIMEFRAMES period)
{
   if(period <= PERIOD_M5)
      return 14;
   if(period <= PERIOD_M30)
      return 45;
   if(period <= PERIOD_H4)
      return 120;
   return 370;
}

string SafeName(string value)
{
   string out = value;
   StringReplace(out, "/", "_");
   StringReplace(out, "\\", "_");
   StringReplace(out, ".", "_");
   StringReplace(out, ":", "_");
   StringReplace(out, " ", "_");
   return out;
}

void WriteStatus(const string request_id, const string symbol, const string timeframe, const string status, const int rows, const string detail, const string export_file)
{
   string result_file = "history_warmup_result_" + request_id + ".csv";
   int handle = FileOpen(result_file, FILE_READ | FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_ANSI, ',');
   if(handle == INVALID_HANDLE)
      return;
   if(FileSize(handle) == 0)
      FileWrite(handle, "request_id", "symbol", "timeframe", "status", "rows", "detail", "export_file");
   FileSeek(handle, 0, SEEK_END);
   FileWrite(handle, request_id, symbol, timeframe, status, rows, detail, export_file);
   FileClose(handle);
}

int ExportRates(const string request_id, const string symbol, const string timeframe, const MqlRates &rates[])
{
   string export_file = "history_warmup_bars_" + request_id + "_" + SafeName(symbol) + "_" + timeframe + ".csv";
   int handle = FileOpen(export_file, FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_ANSI, ',');
   if(handle == INVALID_HANDLE)
      return 0;
   FileWrite(handle, "time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume");
   int n = ArraySize(rates);
   for(int i = 0; i < n; i++)
   {
      FileWrite(
         handle,
         TimeToString(rates[i].time, TIME_DATE | TIME_MINUTES),
         DoubleToString(rates[i].open, _Digits),
         DoubleToString(rates[i].high, _Digits),
         DoubleToString(rates[i].low, _Digits),
         DoubleToString(rates[i].close, _Digits),
         (long)rates[i].tick_volume,
         (int)rates[i].spread,
         (long)rates[i].real_volume
      );
   }
   FileClose(handle);
   return n;
}

int RequestAndExport(const string request_id, const string symbol, const string timeframe, const datetime start_time, const datetime end_time, string &export_file)
{
   ENUM_TIMEFRAMES period = ParseTimeframe(timeframe);
   int chunk_seconds = ChunkDays(period) * 86400;
   MqlRates all_rates[];
   ArrayResize(all_rates, 0);

   ResetLastError();
   if(!SymbolSelect(symbol, true))
   {
      WriteStatus(request_id, symbol, timeframe, "symbol_select_failed", 0, IntegerToString(GetLastError()), "");
      return 0;
   }

   for(datetime cursor = start_time; cursor < end_time; cursor += chunk_seconds)
   {
      datetime chunk_end = cursor + chunk_seconds - 1;
      if(chunk_end > end_time)
         chunk_end = end_time;

      MqlRates rates[];
      int copied = -1;
      int last_error = 0;
      for(int attempt = 0; attempt < InpRetries; attempt++)
      {
         ResetLastError();
         copied = CopyRates(symbol, period, cursor, chunk_end, rates);
         last_error = GetLastError();
         if(copied > 0)
            break;
         Sleep(InpSleepMs);
      }

      if(copied > 0)
      {
         int old_size = ArraySize(all_rates);
         ArrayResize(all_rates, old_size + copied);
         for(int i = 0; i < copied; i++)
            all_rates[old_size + i] = rates[i];
      }
      else
      {
         PrintFormat("HistoryWarmupByRequest: no bars for %s %s %s..%s error=%d",
                     symbol, timeframe, TimeToString(cursor), TimeToString(chunk_end), last_error);
      }
   }

   int rows = ArraySize(all_rates);
   if(rows > 0)
   {
      export_file = "history_warmup_bars_" + request_id + "_" + SafeName(symbol) + "_" + timeframe + ".csv";
      ExportRates(request_id, symbol, timeframe, all_rates);
      WriteStatus(request_id, symbol, timeframe, "ok", rows, "exported", export_file);
   }
   else
   {
      WriteStatus(request_id, symbol, timeframe, "empty", 0, "CopyRates returned no in-range bars", "");
   }
   return rows;
}

void OnStart()
{
   int handle = FileOpen(InpRequestFile, FILE_READ | FILE_CSV | FILE_COMMON | FILE_ANSI, ',');
   if(handle == INVALID_HANDLE)
   {
      PrintFormat("HistoryWarmupByRequest: cannot open %s error=%d", InpRequestFile, GetLastError());
      return;
   }

   while(!FileIsEnding(handle))
   {
      string request_id = FileReadString(handle);
      string symbol = FileReadString(handle);
      string timeframe = FileReadString(handle);
      string start_raw = FileReadString(handle);
      string end_raw = FileReadString(handle);

      if(StringLen(request_id) == 0 || StringLen(symbol) == 0 || StringLen(timeframe) == 0)
         continue;
      if(request_id == "request_id")
         continue;

      datetime start_time = StringToTime(start_raw);
      datetime end_time = StringToTime(end_raw);
      string export_file = "";
      if(start_time <= 0 || end_time <= 0 || end_time <= start_time)
      {
         WriteStatus(request_id, symbol, timeframe, "bad_dates", 0, start_raw + ".." + end_raw, "");
         continue;
      }
      RequestAndExport(request_id, symbol, timeframe, start_time, end_time, export_file);
   }

   FileClose(handle);
}
