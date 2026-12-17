# SPDX-License-Identifier: Apache-2.0
"""Match the eye line and interocular distance for Studio 01 and Studio 09."""
from pathlib import Path
from compare22 import compare

if __name__ == '__main__':
    compare(Path('OpenStage_23_Comparison.mp4'),Path('build/v22/long'),Path('build/v23/long'),
            labels=(('Resting smile','STUDIO 01'),('Neutral','STUDIO 09')),
            crops=('824:1008:54:10','960:1174:0:0'),height=880)
