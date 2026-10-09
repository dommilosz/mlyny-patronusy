
def init_camera():
    from camera import Camera, PixelFormat, FrameSize

    cam = Camera(
        pixel_format=PixelFormat.GRAYSCALE,
        frame_size=FrameSize.R240X240,
        fb_count=2,
    )
    cam.init()
    return cam

cam = init_camera()

def get_cam():
    return cam