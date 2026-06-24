
//+------------------------------------------------------------------+
//|                                                   ZmqExpert.mq5  |
//|                                      Suno Creative Quantum Bot   |
//+------------------------------------------------------------------+
#property copyright "Suno Creative"
#property link      ""
#property version   "1.00"

// Примітка: Для роботи ZMQ в MT5 необхідно підключити бібліотеку mql-zmq
// (наприклад, https://github.com/dingmaotu/mql-zmq).
// Цей код є структурним шаблоном для обміну даними через ZeroMQ.

#include <Zmq/Zmq.mqh>

Context context( "ZmqExpert" );
Socket socket( context, ZMQ_REQ );

int OnInit()
  {
   Print("Connecting to ZeroMQ server...");
   bool connected = socket.connect("tcp://localhost:5555");
   if(connected)
      Print("Connected to Python ZeroMQ server.");
   else
      Print("Failed to connect.");
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   socket.close();
   context.shutdown();
   Print("ZMQ Connection closed.");
  }

void OnTick()
  {
   // Відправка поточних даних (тіків/ціни) у Python
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   
   string message = StringFormat("{\"symbol\":\"%s\", \"bid\":%f, \"ask\":%f}", _Symbol, bid, ask);
   
   ZmqMsg request(message);
   if(socket.send(request, ZMQ_NOBLOCK)) {
       // Отримання відповіді (сигналу) від Python
       ZmqMsg reply;
       if(socket.recv(reply, ZMQ_NOBLOCK)) {
           string signal = reply.getData();
           Print("Received signal from Python: ", signal);
           
           // Тут логіка відкриття ордерів на основі signal (напр. "buy" / "sell")
       }
   }
  }
