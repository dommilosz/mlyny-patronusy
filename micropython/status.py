import ram_init
import time
            
def set_status(status, status2="0",ttl=10):
    if ttl <= 0:
        return
    try:
        with open("/ram/status.txt", "w") as f:
                f.write(f"{status}\n")
                f.write(f"{status2}\n")
    except:
        time.sleep(0.1)
        return set_status(status,status2,ttl-1)
set_status("","1")  
def get_status(ttl=10):
    if ttl <= 0:
        return (":","1")
    try:
        s1 = ""
        s2 = ""
        with open("/ram/status.txt", "r") as f:
                s1 = f.readline().strip()
                s2 = f.readline().strip()
        if len(s1) < 1:
            s1 = ":"
        return (s1,s2)
    except:
        time.sleep(0.1)
        return get_status(ttl-1)

def is_idle():
    return get_status()[1] == "1" 