"""Private one-shot source resolver. Stream URLs are passed only through a private pipe."""
import sys,json,maximum_stream
if __name__=="__main__":
    try: result={"selected":maximum_stream.inspect(sys.argv[1]),"error":None}
    except Exception as e: result={"selected":None,"error":"Maximum source unavailable: "+type(e).__name__}
    print(json.dumps(result),flush=True)
