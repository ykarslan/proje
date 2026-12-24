"""
Ad Soyad : Yusuf Kağan Arslan
Numara   : 20253004018
Açıklama : Pytest testlerinin src/ altındaki survey_analytics paketini doğrudan import edebilmesi için yol ayarı yapar.
"""

import sys
from pathlib import Path

# Proje kökündeki src/ klasörünü Python modül arama yolunun başına ekle
ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
