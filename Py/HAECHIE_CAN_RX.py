import sys
import can
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets, QtGui

# ====== CAN 설정 ======
bus = can.Bus(
    interface="vector",
    channel=0,
    bitrate=500000,
    app_name="PythonApp"
)

# ====== 데이터 저장 ======
time_step = 0.0005  # 500 µs
x_data, adc_data = [], []
t = 0.0

# ====== GUI 구성 ======
app = QtWidgets.QApplication(sys.argv)
win = QtWidgets.QWidget()
main_layout = QtWidgets.QVBoxLayout(win)

# === 상단 라벨 (최대값 + 현재값) ===
top_layout = QtWidgets.QHBoxLayout()

max_label = QtWidgets.QLabel("Max: ---")
max_label.setStyleSheet("color: red; font-size: 14pt; font-weight: bold;")
top_layout.addWidget(max_label, alignment=QtCore.Qt.AlignRight)

current_label = QtWidgets.QLabel("ADC: ---")
current_label.setStyleSheet("color: red; font-size: 14pt; font-weight: bold;")
top_layout.addWidget(current_label, alignment=QtCore.Qt.AlignRight)

main_layout.addLayout(top_layout)

# === 그래프 ===
pg_win = pg.GraphicsLayoutWidget()
plot = pg_win.addPlot(title="ADC Value vs Time")

# y축: 0 ~ 4095, 확대/축소 제한
plot.setLabel('left', 'ADC Value')
plot.getAxis('left').setPen(pg.mkPen('y'))
plot.setYRange(0, 4095)
plot.setLimits(
    yMin=0,
    yMax=4095,
    minYRange=1,
    maxYRange=4095
)

# x축: 시간, 항상 양수
plot.setLabel('bottom', 'Time', units='s')
plot.setLimits(xMin=0)

curve = plot.plot(pen='y')

# 정수 눈금만 표시
def int_tick_strings(values, scale, spacing):
    return [str(int(v)) for v in values]
plot.getAxis('left').tickStrings = int_tick_strings

main_layout.addWidget(pg_win)

# === 버튼 영역 ===
btn_layout = QtWidgets.QHBoxLayout()
pause_btn = QtWidgets.QPushButton("⏸ Pause")
resume_btn = QtWidgets.QPushButton("▶ Resume")
btn_layout.addWidget(pause_btn)
btn_layout.addWidget(resume_btn)
main_layout.addLayout(btn_layout)

win.setLayout(main_layout)
win.setWindowTitle("CAN ADC Plot")
win.resize(1000, 600)
win.show()

# ====== 상태 변수 ======
plot_enabled = True
latest_adc = 0
max_adc = 0

def pause_plot():
    global plot_enabled
    plot_enabled = False

def resume_plot():
    global plot_enabled
    plot_enabled = True
    curve.setData(x_data, adc_data)

pause_btn.clicked.connect(pause_plot)
resume_btn.clicked.connect(resume_plot)

# ====== 데이터 수신 및 업데이트 ======
def update():
    global t, latest_adc, max_adc
    msg = bus.recv(timeout=0.001)
    if msg is not None and len(msg.data) >= 2:
        adc_value = int.from_bytes(msg.data[0:2], byteorder="big") & 0x0FFF

        x_data.append(t)
        adc_data.append(adc_value)
        t += time_step
        latest_adc = adc_value

        # 최대값 갱신
        if adc_value > max_adc:
            max_adc = adc_value

        if plot_enabled:
            curve.setData(x_data, adc_data)

        # 라벨 갱신
        current_label.setText(f"ADC: {latest_adc}")
        max_label.setText(f"Max: {max_adc}")

timer = QtCore.QTimer()
timer.timeout.connect(update)
timer.start(1)

# ====== 커서 십자선 + 값 표시 ======
vLine = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('w', style=QtCore.Qt.DashLine))
hLine = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen('w', style=QtCore.Qt.DashLine))
plot.addItem(vLine, ignoreBounds=True)
plot.addItem(hLine, ignoreBounds=True)

# 커서 값 표시용 TextItem (네모 박스, 흰색 글씨)
cursor_text = pg.TextItem("", anchor=(0, 1))
cursor_text.setFont(QtGui.QFont("Arial", 10, QtGui.QFont.Bold))
plot.addItem(cursor_text)

vb = plot.vb
def mouseMoved(evt):
    pos = evt[0]  # 마우스 위치
    if plot.sceneBoundingRect().contains(pos):
        mousePoint = vb.mapSceneToView(pos)
        x = mousePoint.x()
        y = mousePoint.y()
        vLine.setPos(x)
        hLine.setPos(y)
        # 커서 텍스트 갱신 (검정 배경 + 흰색 글씨)
        cursor_text.setHtml(
            f"<div style='background-color:black; color:white; padding:2px;'>"
            f"x={int(x)}, y={int(y)}</div>"
        )
        cursor_text.setPos(x, y)

proxy = pg.SignalProxy(plot.scene().sigMouseMoved, rateLimit=60, slot=mouseMoved)

# 안전 종료
try:
    sys.exit(app.exec_())
finally:
    bus.shutdown()
