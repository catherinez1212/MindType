qss = """/*push button in print dialog*/

QPushButton
{
    color: rgb(0, 0, 0);
    background-color: #647342;
    border:4px groove rgb(140,140,120);
    border-radius:4px;
    border-style:outset;
    padding:2px 2px;
}

QPushButton:hover
{
    border:3px groove green;
    padding:2px 2px;
}


QPushButton:disabled
{
    background-color: gray;
    border:3px groove gray;
    padding:2px 2px;
}



QToolButton
{
    /*color: rgb(255, 255, 255);*/
    /*background-color: #647342;*/
    border:1px groove rgb(140,140,120);
    border-radius:5px;
    border-style:outset;
    /*font: bold 36px;
    font-family: Times New Roman SimSun;
    padding:2px 2px;*/
    /*min-width: 40px;
    min-height: 40px;
    max-width: 200px;
    max-height: 80px;*/
}


QToolButton:hover
{
    border:3px groove green;
    font: bold 16px;
    padding:2px 2px;
}


QToolButton:disabled
{
    background-color: gray;
    border:0px;

}


/*QTabWidget*/
QTabWidget::pane { /* The tab widget frame */
    border-top: 2px solid #C2C7CB;
    position: absolute;
    top: -0.5em;
}

QTabWidget::tab-bar {
    alignment: center;
}

/* Style the tab using the tab sub-control. Note that
    it reads QTabBar _not_ QTabWidget */
QTabBar::tab {
    background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                stop: 0 #E1E1E1, stop: 0.4 #DDDDDD,
                                stop: 0.5 #D8D8D8, stop: 1.0 #D3D3D3);
    border: 2px solid #C4C4C3;
    border-bottom-color: #C2C7CB; /* same as the pane color */
    border-top-left-radius: 4px;
    border-top-right-radius: 16px;
    border-bottom-left-radius:16px;
    border-bottom-right-radius:4px;
    min-width: 24ex;
    min-height:6ex;
    padding: 8px;
}

QTabBar::tab:selected, QTabBar::tab:hover {
    /*background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                stop: 0 #fafafa, stop: 0.4 #f4f4f4,
                                stop: 0.5 #e7e7e7, stop: 1.0 #fafafa);*/
    background: rgb(140, 185, 120);
}

QTabBar::tab:selected {
    border-color: #9B9B9B;
    border-bottom-color: #C2C7CB; /* same as pane color */
}
/*end of QTabWidget*/

QLineEdit{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
QSpinBox{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
QComboBox{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
"""

qss1 = """/*push button in print dialog*/

QPushButton
{
    color: rgb(0, 0, 0);
    background-color: #647342;
    border:4px groove rgb(140,140,120);
    border-radius:4px;
    border-style:outset;
    padding:2px 2px;
}

QPushButton:hover
{
    border:3px groove green;
    padding:2px 2px;
}


QPushButton:disabled
{
    background-color: gray;
    border:3px groove gray;
    padding:2px 2px;
}



QToolButton
{
    /*color: rgb(255, 255, 255);*/
    /*background-color: #647342;*/
    border:1px groove rgb(140,140,120);
    border-radius:5px;
    border-style:outset;
    /*font: bold 36px;
    font-family: Times New Roman SimSun;
    padding:2px 2px;*/
    /*min-width: 40px;
    min-height: 40px;
    max-width: 200px;
    max-height: 80px;*/
}


QToolButton:hover
{
    border:3px groove green;
    font: bold 16px;
    padding:2px 2px;
}


QToolButton:disabled
{
    background-color: gray;
    border:0px;

}


/*QTabWidget*/
QTabWidget::pane { /* The tab widget frame */
    border-top: 2px solid #C2C7CB;
    position: absolute;
    top: -0.5em;
}

QTabWidget::tab-bar {
    alignment: center;
}

/* Style the tab using the tab sub-control. Note that
    it reads QTabBar _not_ QTabWidget */
QTabBar::tab {
    background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                stop: 0 #E1E1E1, stop: 0.4 #DDDDDD,
                                stop: 0.5 #D8D8D8, stop: 1.0 #D3D3D3);
    border: 2px solid #C4C4C3;
    border-bottom-color: #C2C7CB; /* same as the pane color */
    border-top-left-radius: 4px;
    border-top-right-radius: 16px;
    border-bottom-left-radius:16px;
    border-bottom-right-radius:4px;
    min-width: 24ex;
    min-height:6ex;
    padding: 8px;
}

QTabBar::tab:selected, QTabBar::tab:hover {
    /*background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                stop: 0 #fafafa, stop: 0.4 #f4f4f4,
                                stop: 0.5 #e7e7e7, stop: 1.0 #fafafa);*/
    background: rgb(140, 185, 120);
}

QTabBar::tab:selected {
    border-color: #9B9B9B;
    border-bottom-color: #C2C7CB; /* same as pane color */
}
/*end of QTabWidget*/
QLabel{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
QLineEdit{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
QSpinBox{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
QComboBox{
alignment: center;
font-family: Times New Roman SimSun;
font: 16px;
}
"""