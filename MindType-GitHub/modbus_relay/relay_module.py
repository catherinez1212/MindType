import serial
import crcmod
from typing import Optional, Tuple, List


class ModbusRTU:
    """Modbus RTUCommunication base class"""

    def __init__(self, device_address: int = 0x01):
        """
        Initialize Modbus RTU communication

        Args:
            device_address: Device address (default: 0x01)
        """
        self.device_address = device_address
        self.serial_port: Optional[serial.Serial] = None
        self.is_connected = False
        # CRC16Configuration (Modbus)
        self.crc16 = crcmod.mkCrcFun(0x18005, rev=True, initCrc=0xFFFF, xorOut=0x0000)

    def connect(self, port: str = 'COM3', baudrate: int = 38400, timeout: float = 1.0) -> Tuple[bool, str]:
        """
        Connect to the serial device

        Args:
            port: Serial port
            baudrate: Baud rate
            timeout: Timeout (seconds)

        Returns:
            (Success status, message)
        """
        try:
            self.serial_port = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=timeout
            )
            self.is_connected = self.serial_port.is_open
            return True, f"Successfully connected to {port}，Baud rate {baudrate}"
        except serial.SerialException as e:
            return False, f"Serial connection error: {e}"
        except Exception as e:
            return False, f"Connection error: {e}"

    def disconnect(self) -> Tuple[bool, str]:
        """Disconnect the serial connection"""
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.close()
                self.is_connected = False
                return True, "Serial port disconnected"
            except Exception as e:
                return False, f"Disconnection error: {e}"
        return False, "Serial port not connected"

    def write_register(self, register_address: int, value: int) -> Tuple[bool, str]:
        """
        Write a single register (Modbus function code 06)

        Args:
            register_address: Register address
            value: Value to write

        Returns:
            (Success status, message)
        """
        if not self.is_connected:
            return False, "Serial port not connected"

        try:
            # Build the Modbus RTU frame
            # Frame structure: [Device address, Function code, High 8 bits of the register address, Low 8 bits of the register address, High 8 bits of the value, Low 8 bits of the value]
            register_high = (register_address >> 8) & 0xFF
            register_low = register_address & 0xFF
            value_high = (value >> 8) & 0xFF
            value_low = value & 0xFF

            hex_cmd = [self.device_address, 0x06, register_high, register_low, value_high, value_low]

            # Compute the CRC checksum
            crc = self.crc16(bytes(hex_cmd))
            crc_bytes = crc.to_bytes(2, byteorder='little')

            # Send the complete frame
            full_cmd = bytes(hex_cmd) + crc_bytes
            self.serial_port.write(full_cmd)

            # Read the response
            response = self.serial_port.read(8)
            if response:
                # Validate the response
                if len(response) >= 8:
                    # Response validation logic can be added
                    return True, f"Register write succeeded: Address={register_address}, Value={value}"
                return True, f"Response received but with abnormal length: {response.hex()}"
            return False, "No device response received"

        except serial.SerialException as e:
            return False, f"Serial communication error: {e}"
        except Exception as e:
            return False, f"Register write error: {e}"

    def __del__(self):
        """Destructor, ensures the connection is closed"""
        if self.is_connected:
            self.disconnect()


class RelayController:
    """Relay controller class"""

    # Key mapping table
    KEY_MAPPING = {
        'ESC': 0,
        'Q': 1, 'W': 2, 'E': 3, 'R': 4, 'T': 5, 'Y': 6, 'U': 7, 'I': 8, 'O': 9, 'P': 10,
        'B': 11, 'DELETE': 12, 'ENTER': 13,
        'SPACE': 16, 'M': 17, 'N': 18, 'V': 19, 'C': 20, 'X': 21, 'Z': 22,
        'L': 23, 'K': 24, 'J': 25, 'H': 26, 'G': 27, 'F': 28, 'D': 29, 'S': 30, 'A': 31
    }

    def __init__(self, device_address: int = 0x01):
        """
        Initialize the relay controller

        Args:
            device_address: Device address (default: 0x01)
        """
        self.modbus = ModbusRTU(device_address)
        self.is_connected = False

    def connect(self, port: str = 'COM3', baudrate: int = 38400, timeout: float = 1.0) -> Tuple[bool, str]:
        """
        Connect to the relay device

        Args:
            port: Serial port
            baudrate: Baud rate
            timeout: Timeout (seconds)

        Returns:
            (Success status, message)
        """
        success, message = self.modbus.connect(port, baudrate, timeout)
        self.is_connected = success
        return success, message

    def disconnect(self) -> Tuple[bool, str]:
        """Disconnect"""
        success, message = self.modbus.disconnect()
        self.is_connected = False
        return success, message

    def press_key(self, key_name: str, duration: int = 30) -> Tuple[bool, str]:
        """
        Press the specified key

        Args:
            key_name: Key name (e.g. 'ESC', 'Q', 'ENTER'etc.)
            duration: Key press duration (unit depends on the device)

        Returns:
            (Success status, message)
        """
        if not self.is_connected:
            return False, "Device not connected"

        if key_name not in self.KEY_MAPPING:
            available_keys = list(self.KEY_MAPPING.keys())
            return False, f"Invalid key name '{key_name}'，Available keys: {available_keys}"

        key_no = self.KEY_MAPPING[key_name]
        return self.modbus.write_register(key_no, duration)

    def press_key_by_number(self, key_no: int, duration: int = 30) -> Tuple[bool, str]:
        """
        Press a key by its index

        Args:
            key_no: Key index (0-31)
            duration: Key press duration

        Returns:
            (Success status, message)
        """
        if not self.is_connected:
            return False, "Device not connected"

        if not 0 <= key_no <= 31:
            return False, f"Key index {key_no} Out of range (0-31)"

        return self.modbus.write_register(key_no, duration)

    def get_available_keys(self) -> List[str]:
        """
        Get the list of available keys

        Returns:
            List of key names
        """
        return list(self.KEY_MAPPING.keys())

    def get_key_number(self, key_name: str) -> Optional[int]:
        """
        Get the index corresponding to a key

        Args:
            key_name: Key name

        Returns:
            Key index; returns None if it does not exist
        """
        return self.KEY_MAPPING.get(key_name)

    # Method kept for compatibility with the original interface
    def set_modbus_relay_run(self, key_NO: int = 0, key_time: int = 30) -> Tuple[bool, str]:
        """Method kept for compatibility with the original interface"""
        return self.press_key_by_number(key_NO, key_time)

    # Provide shortcut methods for common keys
    def press_esc(self, duration: int = 30) -> Tuple[bool, str]:
        return self.press_key('ESC', duration)

    def press_enter(self, duration: int = 30) -> Tuple[bool, str]:
        return self.press_key('ENTER', duration)

    def press_space(self, duration: int = 30) -> Tuple[bool, str]:
        return self.press_key('SPACE', duration)

    def press_delete(self, duration: int = 30) -> Tuple[bool, str]:
        return self.press_key('DELETE', duration)

    # Mapping of all original key methods
    def on_key_ESC(self):
        return self.press_key('ESC')

    def on_key_Q(self):
        return self.press_key('Q')

    def on_key_W(self):
        return self.press_key('W')

    def on_key_E(self):
        return self.press_key('E')

    def on_key_R(self):
        return self.press_key('R')

    def on_key_T(self):
        return self.press_key('T')

    def on_key_Y(self):
        return self.press_key('Y')

    def on_key_U(self):
        return self.press_key('U')

    def on_key_I(self):
        return self.press_key('I')

    def on_key_O(self):
        return self.press_key('O')

    def on_key_P(self):
        return self.press_key('P')

    def on_key_B(self):
        return self.press_key('B')

    def on_key_DELETE(self):
        return self.press_key('DELETE')

    def on_key_ENTER(self):
        return self.press_key('ENTER')

    def on_key_SPACE(self):
        return self.press_key('SPACE')

    def on_key_M(self):
        return self.press_key('M')

    def on_key_N(self):
        return self.press_key('N')

    def on_key_V(self):
        return self.press_key('V')

    def on_key_C(self):
        return self.press_key('C')

    def on_key_X(self):
        return self.press_key('X')

    def on_key_Z(self):
        return self.press_key('Z')

    def on_key_L(self):
        return self.press_key('L')

    def on_key_K(self):
        return self.press_key('K')

    def on_key_J(self):
        return self.press_key('J')

    def on_key_H(self):
        return self.press_key('H')

    def on_key_G(self):
        return self.press_key('G')

    def on_key_F(self):
        return self.press_key('F')

    def on_key_D(self):
        return self.press_key('D')

    def on_key_S(self):
        return self.press_key('S')

    def on_key_A(self):
        return self.press_key('A')


# Usage example
if __name__ == "__main__":
    # Create the controller instance
    controller = RelayController(device_address=0x01)

    # Connect the device
    success, message = controller.connect('COM3', 38400)
    print(f"Connection result: {success}, Message: {message}")

    if success:
        try:
            # Method 1: Use the key name
            result, msg = controller.press_key('ENTER', duration=30)
            print(f"Press the ENTER key: {result}, {msg}")

            # Method 2: Use the key index
            result, msg = controller.press_key_by_number(13, duration=30)
            print(f"Press key 13: {result}, {msg}")

            # Method 3: Use the shortcut method
            result, msg = controller.press_esc(duration=30)
            print(f"Press the ESC key: {result}, {msg}")

            # Get available keys
            keys = controller.get_available_keys()
            print(f"Available keys: {keys}")

        finally:
            # Disconnect
            controller.disconnect()