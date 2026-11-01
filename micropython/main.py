# Boot: przy config.AUTORUN = True odpala aplikację samo.
# W Thonny (paste/debug): ustaw AUTORUN = False.
import config

if config.AUTORUN:
    import start

    start.run()
