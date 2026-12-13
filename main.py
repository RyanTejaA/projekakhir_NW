import datetime
import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIntValidator, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

FILE_DATA = Path("study_logs.json")


class GrafikBatang(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bar_items = []
        self.setMinimumHeight(180)

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self.bar_items:
            painter.drawText(self.rect(), Qt.AlignCenter, "Belum ada data")
            return

        w_area = self.width() - 20
        h_area = self.height() - 40
        max_val = max((val for _, val in self.bar_items), default=0)
        if max_val <= 0:
            max_val = 1

        total_bar = len(self.bar_items)
        slot_w = w_area / total_bar
        bar_w = max(8, int(slot_w * 0.6))

        for idx, (tgl_label, menit) in enumerate(self.bar_items):
            slot_x = 10 + idx * slot_w
            bx = int(slot_x + (slot_w - bar_w) / 2)
            bh = int((menit / max_val) * (h_area - 20))
            by = 20 + (h_area - 20 - bh)

            painter.drawRect(bx, by, bar_w, bh)
            painter.drawText(int(slot_x), 20 + h_area, int(slot_w), 20, Qt.AlignCenter, tgl_label)


class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pomodoro Apps")
        self.resize(420, 620)

        self.data = {}
        if FILE_DATA.exists():
            try:
                loaded = json.loads(FILE_DATA.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data = loaded
            except Exception as err:
                print("Gagal baca log:", err)

        self.tgl_ujung = datetime.date.today()
        self.menit_sesi = 20
        self.sisa_detik = 20 * 60
        self.fase_aktif = "BELAJAR"
        self.sedang_jalan = False
        self.sedang_jeda = False
        self.list_cb = []

        self.qtimer = QTimer(self)
        self.qtimer.setInterval(1000)
        self.qtimer.timeout.connect(self.tick)

        self.setup_ui()
        self.refresh_chart()

    def simpan_ke_file(self):
        try:
            FILE_DATA.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as err:
            print("Gagal simpan log:", err)

    def setup_ui(self):
        wadah = QWidget()
        self.setCentralWidget(wadah)
        susunan = QVBoxLayout(wadah)

        bar_nav = QHBoxLayout()
        tombol_form = QPushButton("Form Belajar")
        tombol_grafik = QPushButton("Grafik")
        tombol_form.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        tombol_grafik.clicked.connect(self.buka_grafik)
        bar_nav.addWidget(tombol_form)
        bar_nav.addWidget(tombol_grafik)
        susunan.addLayout(bar_nav)

        self.stack = QStackedWidget()

        # Halaman 0: Form topik & goal
        hal_form = QWidget()
        form_layout = QVBoxLayout(hal_form)

        form_layout.addWidget(QLabel("Topik Hari Ini:"))
        self.edit_topik = QLineEdit()
        form_layout.addWidget(self.edit_topik)

        form_layout.addWidget(QLabel("Tambah Goal (tekan Enter):"))
        self.edit_goal = QLineEdit()
        self.edit_goal.returnPressed.connect(self.tambah_item_goal)
        form_layout.addWidget(self.edit_goal)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        dalam_scroll = QWidget()
        self.cb_layout = QVBoxLayout(dalam_scroll)
        self.cb_layout.addStretch()
        scroll.setWidget(dalam_scroll)
        form_layout.addWidget(scroll)

        # Halaman 1: Grafik batang, streak, dan navigasi tanggal
        hal_grafik = QWidget()
        grafik_layout = QVBoxLayout(hal_grafik)

        self.lbl_streak = QLabel("Streak: 0 hari")
        grafik_layout.addWidget(self.lbl_streak)

        self.widget_grafik = GrafikBatang()
        grafik_layout.addWidget(self.widget_grafik)

        self.lbl_info_hari = QLabel("")
        self.lbl_info_hari.setWordWrap(True)
        grafik_layout.addWidget(self.lbl_info_hari)

        bar_tgl = QHBoxLayout()
        btn_prev = QPushButton("<")
        btn_prev.clicked.connect(lambda: self.pindah_periode(-7))
        self.lbl_periode = QLabel("")
        self.lbl_periode.setAlignment(Qt.AlignCenter)
        btn_next = QPushButton(">")
        btn_next.clicked.connect(lambda: self.pindah_periode(7))
        bar_tgl.addWidget(btn_prev)
        bar_tgl.addWidget(self.lbl_periode, stretch=1)
        bar_tgl.addWidget(btn_next)
        grafik_layout.addLayout(bar_tgl)

        self.stack.addWidget(hal_form)
        self.stack.addWidget(hal_grafik)
        susunan.addWidget(self.stack)

        # Bagian bawah: input menit, tampilan waktu, dan tombol kontrol
        bar_menit = QHBoxLayout()
        bar_menit.addWidget(QLabel("Menit:"))
        self.edit_menit = QLineEdit(str(self.menit_sesi))
        self.edit_menit.setValidator(QIntValidator(1, 999, self))
        self.edit_menit.textChanged.connect(self.menit_berubah)
        bar_menit.addWidget(self.edit_menit)
        susunan.addLayout(bar_menit)

        self.lbl_fase = QLabel("Fase: BELAJAR")
        self.lbl_timer = QLabel("20:00")
        susunan.addWidget(self.lbl_fase)
        susunan.addWidget(self.lbl_timer)

        bar_kontrol = QHBoxLayout()
        self.btn_utama = QPushButton("Mulai")
        self.btn_utama.clicked.connect(self.toggle_jalan)
        self.btn_reset_awal = QPushButton("Mulai dari Awal")
        self.btn_reset_awal.clicked.connect(self.reset_ke_awal)
        bar_kontrol.addWidget(self.btn_utama)
        bar_kontrol.addWidget(self.btn_reset_awal)
        susunan.addLayout(bar_kontrol)

    def tambah_item_goal(self):
        teks = self.edit_goal.text().strip()
        if not teks:
            return
        cb = QCheckBox(teks)
        self.list_cb.append(cb)
        self.cb_layout.insertWidget(self.cb_layout.count() - 1, cb)
        self.edit_goal.clear()

    def buka_grafik(self):
        self.refresh_chart()
        self.stack.setCurrentIndex(1)

    def pindah_periode(self, hari):
        self.tgl_ujung = self.tgl_ujung + datetime.timedelta(days=hari)
        self.refresh_chart()

    def refresh_chart(self):
        hari_ini = datetime.date.today()
        str_today = hari_ini.strftime("%Y-%m-%d")
        menit_today = sum(x.get("minutes", 0) for x in self.data.get(str_today, []))

        if menit_today > 0:
            cur = hari_ini
        else:
            kemarin = hari_ini - datetime.timedelta(days=1)
            str_kemarin = kemarin.strftime("%Y-%m-%d")
            if sum(x.get("minutes", 0) for x in self.data.get(str_kemarin, [])) <= 0:
                cur = None
            else:
                cur = kemarin

        streak = 0
        while cur is not None:
            kunci = cur.strftime("%Y-%m-%d")
            if sum(x.get("minutes", 0) for x in self.data.get(kunci, [])) > 0:
                streak += 1
                cur = cur - datetime.timedelta(days=1)
            else:
                break

        self.lbl_streak.setText(f"Streak: {streak} hari")

        tgl_awal = self.tgl_ujung - datetime.timedelta(days=6)
        items = []
        ringkasan = []
        for offset in range(6, -1, -1):
            t = self.tgl_ujung - datetime.timedelta(days=offset)
            kunci = t.strftime("%Y-%m-%d")
            lbl = t.strftime("%d/%m")
            tot = sum(x.get("minutes", 0) for x in self.data.get(kunci, []))
            items.append((lbl, tot))
            ringkasan.append(f"{lbl}: {tot} mnt")

        self.widget_grafik.bar_items = items
        self.widget_grafik.update()
        self.lbl_info_hari.setText(" | ".join(ringkasan))
        self.lbl_periode.setText(f"{tgl_awal.strftime('%d/%m/%Y')} - {self.tgl_ujung.strftime('%d/%m/%Y')}")

    def menit_berubah(self, teks):
        if self.sedang_jalan:
            return
        self.menit_sesi = int(teks) if teks.isdigit() and int(teks) > 0 else 1
        self.fase_aktif = "BELAJAR"
        self.sedang_jeda = False
        self.sisa_detik = self.menit_sesi * 60
        self.update_label_waktu()

    def toggle_jalan(self):
        if not self.sedang_jalan:
            if not self.sedang_jeda and self.fase_aktif == "BELAJAR":
                raw = self.edit_menit.text().strip()
                self.menit_sesi = int(raw) if raw.isdigit() and int(raw) > 0 else 20
                self.sisa_detik = self.menit_sesi * 60
            self.edit_menit.setReadOnly(True)
            self.sedang_jalan = True
            self.sedang_jeda = False
            self.btn_utama.setText("Jeda")
            self.qtimer.start()
        else:
            self.qtimer.stop()
            self.sedang_jalan = False
            self.sedang_jeda = True
            self.btn_utama.setText("Lanjut")

    def reset_ke_awal(self):
        self.qtimer.stop()
        self.sedang_jalan = False
        self.sedang_jeda = False
        self.fase_aktif = "BELAJAR"
        raw = self.edit_menit.text().strip()
        self.menit_sesi = int(raw) if raw.isdigit() and int(raw) > 0 else 20
        self.sisa_detik = self.menit_sesi * 60
        self.edit_menit.setReadOnly(False)
        self.btn_utama.setText("Mulai")
        self.update_label_waktu()

    def tick(self):
        if self.sisa_detik > 0:
            self.sisa_detik -= 1
            self.update_label_waktu()
            return

        self.qtimer.stop()
        self.sedang_jalan = False
        self.sedang_jeda = False
        self.btn_utama.setText("Mulai")

        if self.fase_aktif == "BELAJAR":
            topik = self.edit_topik.text().strip() or "Sesi Belajar"
            goals = [cb.text() for cb in self.list_cb if cb.isChecked()]
            tgl_str = datetime.date.today().strftime("%Y-%m-%d")

            self.data.setdefault(tgl_str, []).append(
                {"activity": topik, "goals": goals, "minutes": self.menit_sesi}
            )
            self.simpan_ke_file()
            self.tgl_ujung = datetime.date.today()
            self.refresh_chart()

            self.fase_aktif = "ISTIRAHAT"
            self.sisa_detik = max(1, round((self.menit_sesi * 60) / 4))
            self.update_label_waktu()
        else:
            self.fase_aktif = "BELAJAR"
            self.sisa_detik = self.menit_sesi * 60
            self.edit_menit.setReadOnly(False)
            self.update_label_waktu()

    def update_label_waktu(self):
        m, s = divmod(max(0, self.sisa_detik), 60)
        self.lbl_fase.setText(f"Fase: {self.fase_aktif}")
        self.lbl_timer.setText(f"{m:02d}:{s:02d}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    jendela = MainApp()
    jendela.show()
    sys.exit(app.exec())