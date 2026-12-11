"""パン・チルトを片軸ずつ動かして回転方向を確認する。"""

from time import sleep

from src.hardware.gimbal import Gimbal


def main() -> None:
    gimbal = Gimbal.from_yaml()
    try:
        pan_initial = gimbal.pan.angle
        tilt_initial = gimbal.tilt.angle
        if pan_initial is None or tilt_initial is None:
            raise ValueError("回転方向の確認には YAML の initial_angle が必要です")

        sleep(1)
        print("パンを初期角度から +5° 動かします", flush=True)
        gimbal.set_gimbal(pan_initial + 5, tilt_initial)
        sleep(1)
        gimbal.set_gimbal(pan_initial, tilt_initial)
        sleep(1)

        print("チルトを初期角度から +5° 動かします", flush=True)
        gimbal.set_gimbal(pan_initial, tilt_initial + 5)
        sleep(1)
        gimbal.set_gimbal(pan_initial, tilt_initial)
        sleep(1)
    finally:
        gimbal.close()


if __name__ == "__main__":
    main()
