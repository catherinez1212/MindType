import sys
import PySide2
from PySide2.QtWidgets import QApplication
from shatfDrive.motorWin import MainWindow
from ui.uiQSS import qss

if __name__ == '__main__':
    """Main program enters the loop"""
    app = QApplication(sys.argv)
    w = MainWindow()
    app.setStyleSheet(qss)
    w.show()
    sys.exit(app.exec_())