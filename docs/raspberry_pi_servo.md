# Raspberry Pi 5 サーボモータ制御の基礎

## 1. 目的・前提

Raspberry Pi 5から一般的なPWM式サーボモータを制御するために必要な処理、関数、プログラム構成を整理する。位置制御サーボと360°連続回転サーボを対象とし、実装例では連続回転サーボを使用する。

STS3215などのシリアル通信式サーボは制御方式が異なるため、本資料の対象外とする。

## 2. プログラムの必須構成

| 構成要素 | 役割 | 必要性 |
|---|---|---|
| ライブラリのインポート | GPIO・PWMの操作 | 必須 |
| GPIOピンの設定 | 制御信号の出力先の指定 | 必須 |
| PWM周期の設定 | 信号の繰り返し周期を指定 | 必須 |
| パルス幅の設定 | 角度または回転方向・速度を指令 | 必須 |
| 初期化処理 | 起動時の出力状態を設定 | 必須 |
| 制御関数 | 上位プログラムから操作 | 推奨 |
| 出力制限 | 異常な制御入力を防止 | 推奨 |
| 停止・終了処理 | 安全な停止とGPIOの解放 | 推奨（実機では重要） |

## 3. PWM制御の原理

一般的なPWM式サーボでは、一定周期で繰り返されるHIGHパルスの幅によって制御指令を与える。代表的な周期は20 ms（50 Hz）である。

```text
         HIGH
         ┌────┐                         ┌────┐
LOW ─────┘    └─────────────────────────┘    └──
         |<-->| パルス幅 t_p
         |<---------- 周期 T ---------->|
```

| パルス幅 | デューティ比（50 Hz） | 180°位置制御サーボ | 360°連続回転サーボ |
|---|---:|---|---|
| 1.0 ms | 5.0% | 0°付近 | 一方向に高速回転 |
| 1.5 ms | 7.5% | 90°付近 | 停止付近 |
| 2.0 ms | 10.0% | 180°付近 | 反対方向に高速回転 |

上記は代表例であり、パルス幅、回転方向、角度範囲、停止点は製品ごとに異なる。連続回転サーボでは回転角度ではなく、回転方向と速度の目安を指令する。入力と実際の回転速度が線形になるとは限らない。

周期を $T$、パルス幅を $t_p$ とすると、周波数 $f$ とデューティ比 $D$ は以下の式で求められる。

$$
f = \frac{1}{T}, \qquad D = \frac{t_p}{T}\times 100\ \% 
$$

正規化された制御入力 $u\in[-1,1]$ とパルス幅の関係は、最小・最大パルス幅をそれぞれ $t_{\min},t_{\max}$ として、

$$
t_p = t_{\min} + \frac{u+1}{2}(t_{\max}-t_{\min})
$$

となる。例えば1.0～2.0 msを使用する場合は、$t_p=1.5+0.5u$ [ms] となる。

## 4. 環境構築

Raspberry Pi OS上で、GPIO Zeroとlgpioを使用する。Raspberry Pi 5では従来のRPi.GPIOやpigpioを前提としたコードがそのまま動作しない場合がある。

```bash
sudo apt update
sudo apt install python3-gpiozero python3-lgpio
```

| ライブラリ・クラス | 用途 |
|---|---|
| `gpiozero.Servo` | -1～1の正規化された値によるPWM制御 |
| `gpiozero.AngularServo` | 角度指定による位置制御 |
| `gpiozero.pins.lgpio.LGPIOFactory` | GPIOを操作するバックエンド |
| `time.sleep` | 動作確認時の待機処理 |

## 5. 必須のコード・関数

### 5.1 インポート

```python
from gpiozero import Servo, AngularServo
from gpiozero.pins.lgpio import LGPIOFactory
from time import sleep
```

### 5.2 初期化

```python
factory = LGPIOFactory()
servo = Servo(
    18,
    initial_value=0.0,
    min_pulse_width=0.001,
    max_pulse_width=0.002,
    frame_width=0.020,
    pin_factory=factory,
)
```

| 引数 | 内容 |
|---|---|
| `18` | BCM GPIO番号（GPIO18は物理ピン12） |
| `initial_value` | 起動時の制御入力（0は中立パルス） |
| `min_pulse_width` | 最小パルス幅 [s] |
| `max_pulse_width` | 最大パルス幅 [s] |
| `frame_width` | PWM周期 [s] |
| `pin_factory` | GPIO操作のバックエンド |

### 5.3 制御入力の設定

```python
servo.value = 0.3   # 一方向への回転指令
servo.value = 0.0   # 中立（停止付近）
servo.value = -0.3  # 反対方向への回転指令
```

実際の停止入力は個体差があるため、実機で校正する。

位置制御サーボの場合は `AngularServo` を利用できる。

```python
# 別の実行例（同じGPIOでServoと同時に使用しない）
angular = AngularServo(
    18,
    min_angle=0,
    max_angle=180,
    initial_angle=90,
    min_pulse_width=0.001,
    max_pulse_width=0.002,
    frame_width=0.020,
    pin_factory=factory,
)
angular.angle = 45
angular.close()
```

機械的な可動範囲を超えないよう、角度とパルス幅の設定値は製品仕様に合わせる。

### 5.4 出力制限

PID制御などの出力をサーボに渡す際には、入力範囲を制限する。

```python
def set_servo(u: float) -> None:
    """制御入力を-1.0～1.0に制限して出力する。"""
    servo.value = max(-1.0, min(1.0, u))
```

### 5.5 停止・終了処理

```python
servo.value = 0.0  # 校正済みの停止入力に置き換える
sleep(0.2)
servo.close()
factory.close()
```

連続回転サーボには停止指令を送ってからGPIOを解放する。`close()` やPWM信号の消失だけで安全に停止するとは限らないため、必要に応じて電源遮断や非常停止機構を設ける。位置制御サーボの `value=0` は中間位置への指令であり、停止指令ではない。

## 6. 最小構成の動作確認プログラム

ファイル名：`servo_test.py`

```python
from gpiozero import Servo
from gpiozero.pins.lgpio import LGPIOFactory
from time import sleep

# 設定値（製品仕様・実機に合わせて調整）
SERVO_PIN = 18
STOP_VALUE = 0.0

factory = LGPIOFactory()
try:
    servo = Servo(
        SERVO_PIN,
        initial_value=STOP_VALUE,
        min_pulse_width=0.001,
        max_pulse_width=0.002,
        frame_width=0.020,
        pin_factory=factory,
    )

    def set_servo(u: float) -> None:
        """制御入力を-1.0～1.0に制限する。"""
        servo.value = max(-1.0, min(1.0, u))

    try:
        set_servo(0.3)
        sleep(2)

        set_servo(STOP_VALUE)
        sleep(1)

        set_servo(-0.3)
        sleep(2)
    finally:
        try:
            set_servo(STOP_VALUE)
            sleep(0.2)
        finally:
            servo.close()
finally:
    factory.close()
```

実行方法：

```bash
python3 servo_test.py
```

期待する動作は、一方向に2秒回転、中立状態で1秒待機、反対方向に2秒回転、停止・終了である。初回は負荷を外し、停止入力が正しく機能することを確認する。

## 7. 制御システムへの組み込み

倒立振子や物体追跡では、サーボ操作を独立したドライバモジュールとして実装すると、制御アルゴリズムとハードウェア依存の処理を分離できる。

```text
project/
├── main.py
├── config.py
├── drivers/
│   ├── servo.py
│   ├── mpu6050.py
│   └── as5600.py
└── control/
    └── pid.py
```

| 関数・メソッド | 役割 |
|---|---|
| `__init__()` | GPIO・PWMの初期化 |
| `set_output(u)` | 正規化した制御入力の出力 |
| `set_angle(angle)` | 位置制御サーボの角度指定（該当機種のみ） |
| `stop()` | 連続回転サーボへの停止指令 |
| `close()` | GPIOの解放 |
| `calibrate()` | 停止位置・出力範囲の調整（任意） |

制御系の概念図：

```mermaid
flowchart LR
    R[目標値] --> C[PID制御器]
    C -->|制御入力 u| D[サーボドライバ]
    D -->|PWM| M[サーボモータ・制御対象]
    M --> S[センサ]
    S -->|測定値| C
```

PID制御器は目標値と測定値から制御入力を計算し、サーボドライバは入力制限とPWM出力を担当する。

## 8. 配線・実装上の注意点

- サーボは原則として定格電圧・必要電流を満たす外部電源から給電する。
- Raspberry Piとサーボ電源のGNDを共通にする。
- GPIOからは制御信号のみを出力し、サーボの電源を供給しない。
- サーボの信号入力が3.3 Vロジックに対応していることを確認する。Raspberry PiのGPIOに5 Vを入力しない。
- Linux上のソフトウェアPWMにはタイミングのばらつき（ジッタ）が生じる可能性がある。
- 高精度なPWMが必要な場合は、ハードウェアPWMやPCA9685などの外部PWM生成回路を検討する。
- 倒立振子への適用では、単体動作確認後に回転速度、応答遅延、PWMの安定性、制御周期を評価する。

## 9. 参考資料

- GPIO Zero 公式APIリファレンス（Servo・AngularServo）：https://gpiozero.readthedocs.io/en/stable/api_output.html
- GPIO Zero Pin Factory リファレンス：https://gpiozero.readthedocs.io/en/stable/api_pins.html

本資料のコードは一般的なPWM式サーボを前提とするサンプルであり、実機での動作検証は未実施である。
