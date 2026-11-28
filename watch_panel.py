from fetching_panel import FetchingPanel as StatusBase
from industrial_fetch import IndustrialHUD
class WatchPanel(IndustrialHUD,StatusBase):
 core='PLAYBACK CORE'
 def __init__(self,parent=None):
  super().__init__(parent);self.setup_industrial()
  self.setAccessibleName('Playback source resolution')
