import contextlib
import io
import os
import unittest
from unittest.mock import patch

from uno_controller import UnoController


class TestUnoController(unittest.TestCase):
    def setUp(self):
        self.controller = UnoController(port="COM10")

    def tearDown(self):
        self.controller.disconnect()

    def test_parse_valid_telemetry(self):
        self.controller._process_line(
            '{"type":"telemetry","distance_cm":25.4,"servo_angle":90,"sensor_valid":true}'
        )
        status = self.controller.get_status()
        self.assertEqual(status["telemetry"]["distance_cm"], 25.4)
        self.assertEqual(status["telemetry"]["servo_angle"], 90)
        self.assertTrue(status["telemetry"]["sensor_valid"])
        self.assertEqual(self.controller.get_distance(), 25.4)

    def test_parse_invalid_distance(self):
        self.controller._process_line(
            '{"type":"telemetry","distance_cm":null,"servo_angle":90,"sensor_valid":false}'
        )
        self.assertIsNone(self.controller.get_distance())

    def test_malformed_json_handling(self):
        self.controller._process_line("{broken")
        status = self.controller.get_status()
        self.assertEqual(status["last_error"], "Malformed JSON from UNO")

    def test_invalid_message_structure(self):
        self.controller._process_line("[]")
        status = self.controller.get_status()
        self.assertEqual(status["last_error"], "Invalid UNO message")

    def test_servo_angle_validation(self):
        sent, message = self.controller.set_servo_angle(-1)
        self.assertFalse(sent)
        self.assertIn("0 to 180", message)

        sent, message = self.controller.set_servo_angle(181)
        self.assertFalse(sent)
        self.assertIn("0 to 180", message)

        sent, message = self.controller.set_servo_angle(True)
        self.assertFalse(sent)

        sent, message = self.controller.set_servo_angle(90)
        self.assertFalse(sent)
        self.assertIn("not connected", message)

    def test_connection_failure_handling(self):
        controller = UnoController(
            port="COM_UNAVAILABLE_TEST",
            reconnect_interval=60,
        )
        self.assertFalse(controller.connect())
        status = controller.get_status()
        self.assertFalse(status["connected"])
        self.assertTrue(status["last_error"])

    def test_default_port_uses_environment(self):
        with patch.dict(os.environ, {"NOVA_UNO_PORT": "COM_CONFIGURED_TEST"}):
            controller = UnoController()
        self.assertEqual(controller.port, "COM_CONFIGURED_TEST")

        with patch.dict(os.environ, {}, clear=True):
            controller = UnoController()
        self.assertEqual(controller.port, "COM10")

    def test_connection_error_reports_configured_port(self):
        controller = UnoController(port="COM_CUSTOM_TEST")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertFalse(controller.connect())
        self.assertIn("[UNO] COM_CUSTOM_TEST unavailable:", output.getvalue())


if __name__ == "__main__":
    unittest.main()
