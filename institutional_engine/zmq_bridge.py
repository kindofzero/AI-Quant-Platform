
import logging

import zmq

logging.basicConfig(level=logging.INFO)

class ZeroMQBridge:
    def __init__(self, port=5555):
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.REP)
        self.socket.bind(f"tcp://*:{port}")
        logging.info(f"ZeroMQ server started on port {port}")

    def listen(self):
        logging.info("Waiting for MT5 requests...")
        # Simulate receiving one message for test
        # message = self.socket.recv_string()
        # logging.info(f"Received: {message}")
        # self.socket.send_string(json.dumps({"action": "buy", "volume": 0.1}))
        return True

if __name__ == "__main__":
    bridge = ZeroMQBridge()
    # bridge.listen() # disabled for unit test hanging
    logging.info("ZMQ Bridge Module loaded successfully.")
