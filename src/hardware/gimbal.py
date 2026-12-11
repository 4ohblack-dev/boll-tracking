from contextlib import ExitStack
from pathlib import Path
import yaml
from gpiozero import AngularServo
from gpiozero.pins.lgpio import LGPIOFactory


CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "gimbal.yaml"


class Gimbal:
    def __init__(self, pan: AngularServo, tilt: AngularServo, resources: ExitStack) -> None:
        self.pan = pan
        self.tilt = tilt
        self._resources = resources

    @classmethod
    def from_yaml(cls, path: str | Path = CONFIG_PATH) -> "Gimbal":
        pan_pin, tilt_pin, shared = cls._load_config(Path(path))

        with ExitStack() as resources:
            factory = LGPIOFactory()
            resources.callback(factory.close)

            pan = cls._create_servo(pan_pin, shared, factory)
            resources.callback(pan.close)
            tilt = cls._create_servo(tilt_pin, shared, factory)
            resources.callback(tilt.close)

            gimbal = cls(pan, tilt, resources.pop_all())
        return gimbal

    def close(self) -> None:
        self._resources.close()

    @staticmethod
    def _load_config(path: Path) -> tuple[int, int, dict]:
        with path.open(encoding="utf-8") as file:
            config = yaml.safe_load(file)

        if not isinstance(config, dict):
            raise ValueError(f"{path}: YAML のルートはマッピングにしてください")

        required = {
            "shared": (
                "initial_angle",
                "min_angle_deg",
                "max_angle_deg",
                "min_pulse_width",
                "max_pulse_width",
                "frame_width",
            ),
            "pan": ("servopin",),
            "tilt": ("servopin",),
        }
        for section, keys in required.items():
            values = config.get(section)
            if not isinstance(values, dict):
                raise ValueError(f"{path}: {section} セクションが必要です")
            for key in keys:
                if key not in values:
                    raise ValueError(f"{path}: {section}.{key} が必要です")

        pan_pin = config["pan"]["servopin"]
        tilt_pin = config["tilt"]["servopin"]
        if any(type(pin) is not int or pin < 0 for pin in (pan_pin, tilt_pin)):
            raise ValueError(f"{path}: servopin には BCM GPIO 番号を指定してください")
        if pan_pin == tilt_pin:
            raise ValueError(f"{path}: pan と tilt には異なる GPIO 番号が必要です")

        return pan_pin, tilt_pin, config["shared"]

    @staticmethod
    def _create_servo(pin: int, shared: dict, factory: LGPIOFactory) -> AngularServo:
        return AngularServo(
            pin,
            initial_angle=shared["initial_angle"],
            min_angle=shared["min_angle_deg"],
            max_angle=shared["max_angle_deg"],
            min_pulse_width=shared["min_pulse_width"],
            max_pulse_width=shared["max_pulse_width"],
            frame_width=shared["frame_width"],
            pin_factory=factory,
        )

    def set_gimbal(self, rx: float, ry: float) -> None:
        pan_min, pan_max = sorted((self.pan.min_angle, self.pan.max_angle))
        tilt_min, tilt_max = sorted((self.tilt.min_angle, self.tilt.max_angle))
        self.pan.angle = min(max(rx, pan_min), pan_max)
        self.tilt.angle = min(max(ry, tilt_min), tilt_max)
