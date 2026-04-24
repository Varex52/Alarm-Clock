import paho.mqtt.client as mqtt
import json

THINGSBOARD_HOST = 'thingsboard.cs.cf.ac.uk'
ACCESS_TOKEN = "W3lcQZ3QL6aH3uKD6dgo"

class MQTTService:
    def __init__(self, alarm_service):
        self.alarm_service = alarm_service
        self.client = mqtt.Client()
        self.client.username_pw_set(ACCESS_TOKEN)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, rc, *extra_params):
        client.subscribe('v1/devices/me/attributes')
        print('MQTT Connected')

    def _on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
            if isinstance(data, dict) and 'alarm_data' in data:
                if self.alarm_service.update_alarms(data['alarm_data']):
                    print("New alarms received and processed")
        except Exception as e:
            print(f"MQTT message error: {e}")

    def connect(self):
        try:
            self.client.connect(THINGSBOARD_HOST, 1883, 60)
            self.client.loop_start()
            return True
        except Exception as e:
            print(f"MQTT connection failed: {e}")
            return False

    def publish(self, topic, payload):
        self.client.publish(topic, payload, qos=1)

    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()