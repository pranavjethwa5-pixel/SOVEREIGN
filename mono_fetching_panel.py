from fetching_panel import FetchingPanel as StatusBase
from industrial_fetch import IndustrialHUD
class FetchingPanel(IndustrialHUD,StatusBase):
 core='SEARCH CORE'
 def __init__(self,parent=None):
  super().__init__(parent);self.setup_industrial()
  self.setAccessibleName('Search status')
