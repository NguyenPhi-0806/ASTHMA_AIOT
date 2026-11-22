"""MQTT bridge: paho client, handler injectable for brokerless tests."""
from .store import parse_record

TOPIC_EVENTS = "asthma/events"
TOPIC_STATUS = "asthma/status"
TOPIC_ENV = "asthma/env"


class Bridge:
    def __init__(self, store, host, port):
        self.store = store
        self.host = host
        self.port = port
        self.state = "offline"
        self._client = None

    def feed(self, topic, payload):
        """Route one message (used by paho callback AND tests). Never raises."""
        try:
            return self._feed_inner(topic, payload)
        except Exception:
            return False

    def _feed_inner(self, topic, payload):
        if topic == TOPIC_EVENTS:
            return self.store.add(parse_record(payload)) if self.store else False
        if topic == TOPIC_ENV:
            import json
            if isinstance(payload, (bytes, bytearray)):
                payload = bytes(payload)
                if len(payload) > 2048:
                    return False
                payload = payload.decode("utf-8")
            elif not isinstance(payload, str):
                return False
            try:
                d = json.loads(payload)
            except ValueError:
                return False
            if isinstance(d, dict) and self.store is not None:
                self.store.set_env(d)
                return True
            return False
        if topic == TOPIC_STATUS:
            import json
            if isinstance(payload, (bytes, bytearray)):
                payload = bytes(payload)
                if len(payload) > 2048:
                    return False
                payload = payload.decode("utf-8")
            elif not isinstance(payload, str):
                return False
            d = json.loads(payload)
            if isinstance(d, dict) and self.store is not None:
                allow = ("uptime_ms", "events", "dups", "drops", "pub_ok",
                         "pub_pending", "qdrop", "ack_fail", "reprobes",
                         "wifi", "mqtt")
                self.store.set_status({k: d[k] for k in allow if k in d})
                return True
            return False
        if self.store is not None:
            self.store.count_drop()  # topic la: dem, khong im lang
        return False  # unknown topic: ignore

    def start(self):
        import paho.mqtt.client as mqtt

        def on_connect(client, userdata, flags, rc, properties=None):
            if rc == 0:
                self.state = "online"
                client.subscribe([(TOPIC_EVENTS, 0), (TOPIC_STATUS, 0),
                                  (TOPIC_ENV, 0)])
            else:
                self.state = "offline"

        def on_disconnect(client, userdata, flags, rc, properties=None):
            self.state = "offline"

        def on_message(client, userdata, msg):
            self.feed(msg.topic, msg.payload)

        try:
            from paho.mqtt.client import CallbackAPIVersion
            self._client = mqtt.Client(callback_api_version=CallbackAPIVersion.VERSION1)
        except (ImportError, AttributeError, TypeError):
            self._client = mqtt.Client()  # paho 1.x: khong co versioned API
        self._client.on_connect = on_connect
        self._client.on_disconnect = on_disconnect
        self._client.on_message = on_message
        self._client.connect_async(self.host, self.port)
        self._client.loop_start()

    def stop(self):
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
        self.state = "offline"
