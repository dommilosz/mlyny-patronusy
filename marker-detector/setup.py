from pathlib import Path

from setuptools import Extension, setup

ROOT = Path(__file__).resolve().parent
MLYNY = ROOT / "micropython_c" / "mlyny"

setup(
    name="mlyny-c",
    version="0.1.0",
    description="Native mlyny detector (shared C core with MicroPython)",
    ext_modules=[
        Extension(
            "mlyny_c",
            sources=[
                str(MLYNY / "mlyny_core.c"),
                str(MLYNY / "mlyny_cpython.c"),
            ],
            include_dirs=[str(MLYNY)],
        )
    ],
    zip_safe=False,
)
