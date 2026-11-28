"""R05.3 downloader entry point."""
import sys
from download_safe import main
if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:print("ERROR",str(e),flush=True);sys.exit(1)
