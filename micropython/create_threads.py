import _thread
import init_display
#import draw_logo
import ram_init

_thread.stack_size(1024*24)

from gif_routine import gif_loop
_thread.start_new_thread(gif_loop, ())

from webserver import server_loop
_thread.start_new_thread(server_loop, ())

from marker_seek import marker_loop
_thread.start_new_thread(marker_loop, ())



