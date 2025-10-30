import csv
import logging
import tempfile
from collections import defaultdict
from datetime import datetime
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

# Local DB helpers (ensure db.py matches the schema with student_level &
# academic_track)
from db import (
    fetch_logs,
)

# Chart color palette (centralized)
COLOR_PALETTE = {
    "primary": "#1976D2",
    "accent": "#FF5A1F",
    "track_colors": ["#3F51B5", "#4CAF50", "#FFC107"],
    "level_colors": ["#00BCD4", "#E91E63"],
    "trend_color": "#2E8B57",
}

# -----------------------
# Analytics Window (Tabbed)
# -----------------------
class AnalyticsWindow(QDialog):
    """
    Tabbed analytics dashboard.

    Tabs:
    - Source Distribution
    - Academic Track
    - Student Level
    - Daily Trends
    - Compare Tracks (multi-line per track)
    - Data Table (recent interactions)
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("DITA Analytics Dashboard")
        self.resize(1000, 820)

        layout = QVBoxLayout(self)

        # Summary label
        self.summary_label = QLabel("Loading analytics…")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        # Tab widget
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Prepare tabs
        self._prepare_tabs()

        # Buttons row
        btn_layout = QHBoxLayout()
        self.refresh_button = QPushButton("🔄 Refresh")
        self.export_csv_button = QPushButton("📁 Export CSV")
        self.export_pdf_button = QPushButton("📄 Export PDF")
        self.close_button = QPushButton("❌ Close")

        btn_layout.addWidget(self.refresh_button)
        btn_layout.addWidget(self.export_csv_button)
        btn_layout.addWidget(self.export_pdf_button)
        btn_layout.addWidget(self.close_button)
        layout.addLayout(btn_layout)

        # Connect signals
        self.refresh_button.clicked.connect(self.load_data)
        self.export_csv_button.clicked.connect(self.export_to_csv)
        self.export_pdf_button.clicked.connect(self.export_to_pdf)
        self.close_button.clicked.connect(self.close)

        # Load charts immediately
        self.load_data()

    def _prepare_tabs(self) -> None:
        """Create canvases and UI for each analytics tab."""
        # Tabs
        self.source_tab = QWidget()
        self.track_tab = QWidget()
        self.level_tab = QWidget()
        self.trend_tab = QWidget()
        self.compare_tab = QWidget()
        self.table_tab = QWidget()

        # Add tabs
        self.tabs.addTab(self.source_tab, "📊 Source Distribution")
        self.tabs.addTab(self.track_tab, "🎓 Academic Track")
        self.tabs.addTab(self.level_tab, "📚 Student Level")
        self.tabs.addTab(self.trend_tab, "📈 Daily Trends")
        self.tabs.addTab(self.compare_tab, "🧭 Compare Tracks")
        self.tabs.addTab(self.table_tab, "🧾 Data Table")

        # Figures & canvases
        self.source_fig = Figure(figsize=(6, 3))
        self.source_canvas = FigureCanvas(self.source_fig)

        self.track_fig = Figure(figsize=(6, 3))
        self.track_canvas = FigureCanvas(self.track_fig)

        self.level_fig = Figure(figsize=(6, 3))
        self.level_canvas = FigureCanvas(self.level_fig)

        self.trend_fig = Figure(figsize=(7, 3))
        self.trend_canvas = FigureCanvas(self.trend_fig)

        self.compare_fig = Figure(figsize=(7, 4))
        self.compare_canvas = FigureCanvas(self.compare_fig)

        # Layout each chart into its tab
        for canvas, tab in [
            (self.source_canvas, self.source_tab),
            (self.track_canvas, self.track_tab),
            (self.level_canvas, self.level_tab),
            (self.trend_canvas, self.trend_tab),
            (self.compare_canvas, self.compare_tab),
        ]:
            v = QVBoxLayout(tab)
            v.addWidget(canvas)

        # Table tab (recent logs)
        v = QVBoxLayout(self.table_tab)
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Time", "Source", "Level", "Track", "Question", "Response"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.table)

    def load_data(self) -> None:
        """Fetch analytics data and render all charts and table."""
        # Use context manager for DB connections
        from db import connect  # defer import to runtime
        with connect() as conn:
            c = conn.cursor()

            # Totals
            c.execute("SELECT COUNT(*) FROM logs")
            total = c.fetchone()[0] or 0

            # Source breakdown
            c.execute("SELECT source, COUNT(*) FROM logs GROUP BY source")
            counts = dict(c.fetchall())
            local_count = counts.get("local", 0)
            ai_count = counts.get("ai", 0)

            self.summary_label.setText(
                f"<b>Total Queries:</b> {total} &nbsp;&nbsp; "
                f"<b>Local:</b> {local_count} &nbsp;&nbsp; "
                f"<b>AI:</b> {ai_count}<br>"
                "<small>Breakdowns by Source, Level, Track, and Trends.</small>"
            )

            # Render each chart
            self._render_source_chart(local_count, ai_count)
            self._render_track_chart(c)
            self._render_level_chart(c)
            self._render_trend_chart(c)
            self._render_compare_chart(c)
            self._update_table(c)

    # --- individual chart renderers (clear, draw, and refresh canvas) ---
    def _render_source_chart(self, local_count: int, ai_count: int) -> None:
        ax = self.source_fig.subplots()
        ax.clear()
        bars = ax.bar(
            ["Local", "AI"],
            [local_count, ai_count],
            color=[COLOR_PALETTE["primary"], COLOR_PALETTE["accent"]],
        )
        for bar in bars:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.1,
                str(int(bar.get_height())),
                ha="center",
            )
        ax.set_title("Query Source Distribution")
        ax.set_ylabel("Count")
        self.source_canvas.draw()

    def _render_track_chart(self, c) -> None:
        ax = self.track_fig.subplots()
        ax.clear()
        c.execute(
            """
            SELECT academic_track, COUNT(*) FROM logs
            WHERE academic_track IS NOT NULL AND academic_track != ''
            GROUP BY academic_track
            """
        )
        rows = c.fetchall()
        if rows:
            labels, values = zip(*rows)
            ax.bar(labels, values, color=COLOR_PALETTE["track_colors"])
        else:
            ax.text(0.5, 0.5, "No track data yet", ha="center", va="center")
        ax.set_title("Queries by Academic Track")
        ax.set_ylabel("Count")
        self.track_canvas.draw()

    def _render_level_chart(self, c) -> None:
        ax = self.level_fig.subplots()
        ax.clear()
        c.execute(
            """
            SELECT student_level, COUNT(*) FROM logs
            WHERE student_level IS NOT NULL AND student_level != ''
            GROUP BY student_level
            """
        )
        rows = c.fetchall()
        if rows:
            labels, values = zip(*rows)
            ax.bar(labels, values, color=COLOR_PALETTE["level_colors"])
        else:
            ax.text(0.5, 0.5, "No level data yet", ha="center", va="center")
        ax.set_title("Queries by Student Level")
        ax.set_ylabel("Count")
        self.level_canvas.draw()

    def _render_trend_chart(self, c) -> None:
        ax = self.trend_fig.subplots()
        ax.clear()
        c.execute(
            """
            SELECT DATE(created_at), COUNT(*) FROM logs
            GROUP BY DATE(created_at)
            ORDER BY DATE(created_at)
            """
        )
        rows = c.fetchall()
        if rows:
            dates, values = zip(*rows)
            ax.plot(dates, values, marker="o", color=COLOR_PALETTE["trend_color"])
            ax.tick_params(axis="x", rotation=45)
        else:
            ax.text(0.5, 0.5, "No data yet", ha="center", va="center")
        ax.set_title("Daily Query Trends")
        ax.set_ylabel("Queries")
        self.trend_canvas.draw()

    def _render_compare_chart(self, c) -> None:
        """
        Render multi-line chart comparing tracks over time.
        The SQL groups by (track, date) and we build time series per track.
        """
        ax = self.compare_fig.subplots()
        ax.clear()
        c.execute(
            """
            SELECT academic_track, DATE(created_at), COUNT(*) FROM logs
            WHERE academic_track IS NOT NULL AND academic_track != ''
            GROUP BY academic_track, DATE(created_at)
            ORDER BY DATE(created_at)
            """
        )
        rows = c.fetchall()
        if not rows:
            ax.text(0.5, 0.5, "No track comparison data yet", ha="center", va="center")
            self.compare_canvas.draw()
            return

        # Aggregate into per-track time series
        series = defaultdict(lambda: defaultdict(int))
        dates_set = set()
        for track, date_str, cnt in rows:
            series[track][date_str] = cnt
            dates_set.add(date_str)

        # Normalize date order
        dates = sorted(dates_set)

        # Plot each track, filling missing dates with 0
        for i, (track, counts_map) in enumerate(series.items()):
            y = [counts_map.get(d, 0) for d in dates]
            color = COLOR_PALETTE["track_colors"][i % len(COLOR_PALETTE["track_colors"])]
            ax.plot(dates, y, marker="o", label=track, color=color)

        ax.legend(title="Track")
        ax.tick_params(axis="x", rotation=45)
        ax.set_title("Track-wise Query Trends Over Time")
        ax.set_ylabel("Queries")
        self.compare_canvas.draw()

    def _update_table(self, c) -> None:
        """Fill data table with recent logs and the student-level context."""
        logs = fetch_logs(limit=200)
        self.table.setRowCount(len(logs))
        for i, (question, response, source, created_at) in enumerate(logs):
            # fetch level & track for each entry (safe fallback if duplicates)
            c.execute(
                "SELECT student_level, academic_track FROM logs "
                "WHERE question=? AND created_at=? LIMIT 1",
                (question, created_at),
            )
            row = c.fetchone() or ("", "")
            level, track = row
            self.table.setItem(i, 0, QTableWidgetItem(str(created_at)))
            self.table.setItem(i, 1, QTableWidgetItem(source))
            self.table.setItem(i, 2, QTableWidgetItem(level))
            self.table.setItem(i, 3, QTableWidgetItem(track))
            self.table.setItem(i, 4, QTableWidgetItem(question))
            snippet = response[:100] + "…" if response and len(response) > 100 else (response or "")
            self.table.setItem(i, 5, QTableWidgetItem(snippet))

    # -----------------------
    # Export helpers
    # -----------------------
    def export_to_csv(self) -> None:
        """Export logs to CSV for external analysis (Excel/SPSS/etc.)."""
        from db import connect
        with connect() as conn:
            c = conn.cursor()
            c.execute(
                """
                SELECT question, response, source, student_level, academic_track, created_at
                FROM logs
                ORDER BY created_at DESC
                """
            )
            rows = c.fetchall()

        if not rows:
            QMessageBox.information(self, "Export", "No logs available to export.")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save CSV File", "DITA_Analytics.csv", "CSV Files (*.csv)"
        )
        if not filepath:
            return

        try:
            with open(filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Question", "Response", "Source",
                                 "Student Level", "Academic Track", "Timestamp"])
                writer.writerows(rows)
            QMessageBox.information(self, "Export Complete", f"✅ CSV exported to:\n{filepath}")
        except Exception as exc:
            logging.exception("Failed to export CSV: %s", exc)
            QMessageBox.critical(self, "Export Error", str(exc))

    def export_to_pdf(self) -> None:
        """
        Export a PDF report with charts and top N interactions.
        Uses reportlab. The import is deferred to provide an optional dependency.
        """
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save Analytics Report", "DITA_Analytics_Report.pdf", "PDF Files (*.pdf)"
        )
        if not filepath:
            return

        try:
            # Save representative images of the canvases (source + compare)
            temp_files = []
            try:
                for fig in (self.source_fig, self.compare_fig):
                    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                    fig.savefig(tmp.name, bbox_inches="tight")
                    temp_files.append(tmp.name)
            except Exception:
                # fallback: save only the source_fig
                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                self.source_fig.savefig(tmp.name, bbox_inches="tight")
                temp_files = [tmp.name]

            # Lazy import reportlab to avoid hard dependency on module import
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import (
                Image,
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
            from reportlab.lib import colors

            doc = SimpleDocTemplate(filepath, pagesize=A4)
            styles = getSampleStyleSheet()
            elements = []

            elements.append(Paragraph("<b>DITA Analytics Report</b>", styles["Title"]))
            elements.append(Spacer(1, 8))
            elements.append(Paragraph(f"School: Baptist High School Jos", styles["Normal"]))
            elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                                      styles["Normal"]))
            elements.append(Spacer(1, 12))
            elements.append(Paragraph(self.summary_label.text(), styles["Normal"]))
            elements.append(Spacer(1, 12))

            # Insert first saved image
            for img_path in temp_files:
                elements.append(Paragraph("<b>Analytics Chart</b>", styles["Heading2"]))
                elements.append(Image(img_path, width=450, height=300))
                elements.append(Spacer(1, 12))

            # Recent interactions (top 10)
            elements.append(Paragraph("<b>Recent Interactions (Top 10)</b>", styles["Heading2"]))
            headers = ["Time", "Source", "Level", "Track", "Question"]
            data = [headers]

            # Collect rows from the table widget (already loaded)
            for i in range(min(10, self.table.rowCount())):
                row_vals = []
                for col in range(5):  # Time, Source, Level, Track, Question
                    item = self.table.item(i, col)
                    row_vals.append(item.text() if item else "")
                data.append(row_vals)

            table = Table(data, colWidths=[80, 60, 70, 70, 200])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            elements.append(table)
            elements.append(Spacer(1, 12))
            elements.append(Paragraph("<i>Generated by DITA (Digital Intelligent Teaching Assistant)</i>",
                                      styles["Italic"]))

            doc.build(elements)
            QMessageBox.information(self, "Export Complete", f"✅ PDF exported to:\n{filepath}")
        except Exception as exc:
            logging.exception("PDF export failed: %s", exc)
            QMessageBox.critical(self, "Export Error", f"Failed to export PDF:\n{exc}")
        finally:
            # optional: cleanup temp files if desired (not strictly necessary)
            pass
