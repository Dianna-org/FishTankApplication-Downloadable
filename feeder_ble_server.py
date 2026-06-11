import asyncio
import json
import os
import time
from bless import BlessServer, GATTAttributePermissions, GATTCharacteristicProperties

SERVICE_UUID = os.environ.get("FISHTANK_SERVICE_UUID", "0000fff0-0000-1000-8000-00805f9b34fb")
DATA_UUID = os.environ.get("FISHTANK_DATA_UUID", "0000fff1-0000-1000-8000-00805f9b34fb")
COMMAND_UUID = os.environ.get("FISHTANK_COMMAND_UUID", "0000fff2-0000-1000-8000-00805f9b34fb")
DEVICE_NAME = os.environ.get("FISHTANK_BLE_NAME", "SmartFishFeeder")
FEEDER_PIN = int(os.environ.get("FISHTANK_FEEDER_PIN", "18"))
FEED_CYCLES = int(os.environ.get("FISHTANK_FEED_CYCLES", "6"))

server = BlessServer(name=DEVICE_NAME)
last_status = {
    "water_level": "OK",
    "turbidity": "CLEAR_WATER",
    "temperature_c": 24.5,
    "feeder": "ready",
    "last_feed": None
}
servo = None

try:
    from gpiozero import Servo
    servo = Servo(FEEDER_PIN)
    servo.detach()
except Exception as error:
    print(f"Servo not initialized: {error}")


def status_bytes():
    return bytearray(json.dumps(last_status).encode("utf-8"))


def feed_fish():
    last_status["feeder"] = "feeding"
    last_status["last_feed"] = int(time.time())
    if servo is None:
        print("FEED_NOW received. Servo is not initialized, running in simulation mode.")
        time.sleep(1)
        last_status["feeder"] = "ready"
        return
    for _ in range(FEED_CYCLES):
        servo.min()
        time.sleep(0.25)
        servo.max()
        time.sleep(0.25)
    servo.detach()
    last_status["feeder"] = "ready"


def read_request(characteristic, **kwargs):
    characteristic.value = status_bytes()
    return characteristic.value


def write_request(characteristic, value, **kwargs):
    command = bytes(value).decode("utf-8").strip().upper()
    print(f"Received command: {command}")
    if command == "FEED_NOW":
        feed_fish()
        try:
            server.get_characteristic(DATA_UUID).value = status_bytes()
            server.update_value(SERVICE_UUID, DATA_UUID)
        except Exception as error:
            print(f"Could not notify status: {error}")


async def main():
    await server.add_new_service(SERVICE_UUID)
    await server.add_new_characteristic(
        SERVICE_UUID,
        DATA_UUID,
        GATTCharacteristicProperties.read | GATTCharacteristicProperties.notify,
        status_bytes(),
        GATTAttributePermissions.readable
    )
    await server.add_new_characteristic(
        SERVICE_UUID,
        COMMAND_UUID,
        GATTCharacteristicProperties.read | GATTCharacteristicProperties.write,
        bytearray(b"READY"),
        GATTAttributePermissions.readable | GATTAttributePermissions.writeable
    )
    server.read_request_func = read_request
    server.write_request_func = write_request
    await server.start()
    print(f"{DEVICE_NAME} advertising")
    print(f"Service UUID: {SERVICE_UUID}")
    print(f"Data UUID: {DATA_UUID}")
    print(f"Command UUID: {COMMAND_UUID}")
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        await server.stop()


asyncio.run(main())
