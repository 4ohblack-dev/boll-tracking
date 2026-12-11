import cv2

class Camera:
    def __init__(self,camera) -> None:
        self.cap = cv2.VideoCapture(camera,cv2.CAP_V4L2)
        if not self.cap.isOpened():
            raise SystemExit("cannot open camera")

        self.cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter.fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
        self.cap.set(cv2.CAP_PROP_FPS,30)

    def read(self):
        result,frame = self.cap.read()
        return result,frame

    def release(self)-> None:
        self.cap.release()