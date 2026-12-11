"""Local fixture cost and Python allocation profile, including model initialization."""
import json
from pathlib import Path
from time import process_time, perf_counter
import tracemalloc
from drishti import extract

def main():
    page=Path(__file__).resolve().parents[1]/"datasets/notice.html"
    tracemalloc.start()
    wall, cpu=perf_counter(),process_time()
    complete=sum(extract(file=page,instruction="return the headline")["validation_status"]=="complete" for _ in range(100))
    cpu_ms=(process_time()-cpu)*1000/complete
    wall_ms=(perf_counter()-wall)*1000/complete
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"tasks":100,"complete":complete,"mean_cpu_ms":round(cpu_ms,3),"mean_wall_ms":round(wall_ms,3),
            "peak_traced_python_bytes":peak,"paid_api_calls":0,"network_requests":0}

if __name__=="__main__":
    print(json.dumps(main(),indent=2))
