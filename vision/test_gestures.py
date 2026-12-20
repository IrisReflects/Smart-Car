"""Gesture control regression tests with no motor or camera access."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from mambo_web import DogControl
from vision_engine import Vision


class GestureTest(unittest.TestCase):
    def test_classifier(self):
        vision = Vision(None)
        vision.gesture_model = Mock()

        def classify(*categories):
            vision.gesture_model.recognize_for_video.return_value = SimpleNamespace(
                gestures=[[SimpleNamespace(category_name=name, score=score)] for name, score in categories],
                hand_landmarks=[[] for _ in categories],
            )
            return vision.gesture(np.zeros((16, 16, 3), np.uint8))["gesture"]

        for name, command in (("Thumb_Up", "TAIL"), ("Thumb_Down", "DOWN"),
                              ("Pointing_Up", "SIT"), ("ILoveYou", "DISARM")):
            self.assertEqual(classify((name, .9)), command)
            self.assertIsNone(classify((name, .75)))
        self.assertIsNone(classify(("Thumb_Up", .93), ("Closed_Fist", .94)))
        self.assertEqual(classify(("Thumb_Up", .93), ("Open_Palm", .66)), "STOP")

    def test_control(self):
        for fps in (5, 15, 30, 60):
            with self.subTest(fps=fps), patch("mambo_web.monotonic") as clock:
                clock.return_value = 100.
                dog = DogControl()
                dog.port = Mock()
                dog.port.write.side_effect = len
                dog.state, dog.link = "ready", "verified"
                dog.command({"action": "arm"})
                epoch = dog.epoch

                def hold(command, count=fps):
                    for _ in range(count):
                        clock.return_value += 1 / fps
                        dog.gesture(command, epoch)

                hold("TAIL")
                hold("STOP", 2)
                hold("SIT", 2)
                hold("DOWN")
                hold("TAIL")
                hold("SIT")
                hold("START")
                hold("DOWN")
                hold("REVERSE")
                hold("STOP", 2)
                hold("DISARM")
                hold("START")
                self.assertEqual(dog.state, "ready")
                self.assertEqual([call.args[0].strip() for call in dog.port.write.call_args_list],
                                 [b"STOP", b"DOWN", b"TAIL", b"SIT", b"JOY,-100,0",
                                  b"JOY,100,0", b"STOP", b"STOP"])


if __name__ == "__main__":
    unittest.main()
