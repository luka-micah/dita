import html
import logging
from PyQt6.QtCore import pyqtSlot, QTimer
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QTextEdit,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QTextBrowser,
)
from analytics_window import AnalyticsWindow
from dita_worker import DitaWorker

# Local DB helpers (ensure db.py matches the schema with student_level &
# academic_track)
from db import (
    fetch_all_careers,
    init_db,
    log_interaction,
    search_career,
)

# -----------------------
# Main Application UI
# -----------------------
class CareerGuidanceApp(QMainWindow):
    """Main window for the DITA Career Guidance System."""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DITA - Career Guidance System (BHS Jos)")
        self.resize(850, 650)

        # --- Layout setup ---
        layout = QVBoxLayout()

        # ----------------------------
        # Student info dropdowns
        # ----------------------------
        level_layout = QHBoxLayout()
        level_label = QLabel("Student Level:")
        self.level_combo = QComboBox()
        self.level_combo.addItems(["Junior Secondary (JSS)", "Senior Secondary (SSS)"])

        track_label = QLabel("Academic Track:")
        self.track_combo = QComboBox()
        self.track_combo.addItems(["Science", "Arts", "Commercial"])

        level_layout.addWidget(level_label)
        level_layout.addWidget(self.level_combo)
        level_layout.addWidget(track_label)
        level_layout.addWidget(self.track_combo)
        layout.addLayout(level_layout)

        # ----------------------------
        # Career list
        # ----------------------------
        self.tree = QTreeWidget()
        self.tree.setHeaderLabel("Career Options")
        layout.addWidget(QLabel("Select a Career:"))
        layout.addWidget(self.tree)

        # ----------------------------
        # Chat area
        # ----------------------------
        self.chat_output = QTextBrowser()
        self.chat_output.setOpenExternalLinks(True)
        self.chat_output.setOpenLinks(True)
        self.chat_output.setStyleSheet("""
            QTextBrowser {
                font-size: 14px;
                line-height: 1.6em;
                padding: 8px;
                background-color: #fafafa;
                border-radius: 6px;
            }
        """)
        layout.addWidget(QLabel("DITA Assistant:"))
        layout.addWidget(self.chat_output)

        # ----------------------------
        # Input and buttons
        # ----------------------------
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Ask a career-related question...")
        layout.addWidget(self.chat_input)

        self.send_button = QPushButton("Ask DITA")
        layout.addWidget(self.send_button)

        self.analytics_button = QPushButton("View Analytics")
        layout.addWidget(self.analytics_button)

        # ----------------------------
        # Loading indicator (animated)
        # ----------------------------
        self.loading_label = QLabel("")
        self.loading_label.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(self.loading_label)

        # Animation timer
        self.loading_timer = QTimer()
        self.loading_timer.timeout.connect(self.animate_loading)
        self.loading_step = 0

        # ----------------------------
        # Final container
        # ----------------------------
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        # ----------------------------
        # Initialize database
        # ----------------------------
        init_db()
        self.populate_careers()

        # Connect buttons
        self.send_button.clicked.connect(self.on_send)
        self.chat_input.returnPressed.connect(self.on_send)
        self.analytics_button.clicked.connect(self.open_analytics)

        self.worker = None
        self.is_first_chunk = True  # Track if it's the first chunk for proper formatting

    # =====================================================
    #  Database & Tree Population
    # =====================================================
    def populate_careers(self):
        """Load careers dynamically from SQLite database."""
        self.tree.clear()
        careers_by_cat = fetch_all_careers()
        for category, items in careers_by_cat.items():
            parent = QTreeWidgetItem([category])
            for title, desc in items:
                child = QTreeWidgetItem([title])
                child.setToolTip(0, desc)
                parent.addChild(child)
            self.tree.addTopLevelItem(parent)

    # =====================================================
    #  DITA Interaction
    # =====================================================
    def open_analytics(self):
        """Open the analytics dashboard."""
        dashboard = AnalyticsWindow(self)
        dashboard.exec()

    @pyqtSlot()
    def on_send(self):
        """Handle sending user queries to DITA."""
        question = self.chat_input.text().strip()
        if not question:
            return
        self.chat_input.clear()

        level = self.level_combo.currentText()
        track = self.track_combo.currentText()

        # Log user input
        self.chat_output.append(f"<b>You ({level}, {track}):</b> {question}<br>")
        logging.info(f"User asked: {question}")

        # 1️⃣ Try local DB first
        local_match = search_career(question)
        if local_match:
            category, title, desc = local_match
            local_response = f"""
            <b>{title}</b> ({category})<br><br>
            {desc}<br><br>
            <i>This information was retrieved from the local database.</i>
            """
            self.chat_output.append(local_response)
            log_interaction(question, desc, "local", level, track)
            logging.info(f"Served local DB result for: {title}")
            return

        # 2️⃣ If not found, ask DITA (AI)
        self.chat_output.append("<i>[Fetching DITA's response...]</i><br>")
        
        # Clear the previous response area and prepare for new response
        self.is_first_chunk = True
        self.response_buffer = ""  # Buffer to accumulate the full response

        # Show and start animated loading
        self.loading_label.setText("DITA is thinking")
        self.loading_timer.start(500)

        messages = [
            {
                "role": "system",
                "content": (
                    f"You are DITA – the Digital Intelligent Teaching Assistant for Baptist High School Jos. "
                    f"You are advising a {level} student in the {track} track. "
                    "Your role is to guide them toward suitable careers, subject combinations, future relevance of the career, and university paths. "
                    "Be warm, encouraging, and clear. Use relatable Nigerian examples where appropriate."
                    "If you don't know the answer, admit it honestly rather than making something up."
                    "Keep responses concise and focused on career guidance."
                    "End with a follow up question."
                ),
            },
            {"role": "user", "content": question},
        ]

        # Launch background worker
        self.worker = DitaWorker(messages)
        self.worker.text_chunk.connect(self.update_chat)
        self.worker.finished.connect(lambda: self.on_finished_log(question))
        self.worker.start()
        self.send_button.setEnabled(False)

    # =====================================================
    #  Chat Stream Updates
    # =====================================================
    @pyqtSlot(str)
    def update_chat(self, chunk):
        """Append AI response to the chat output."""
        try:
            # If this is the first chunk, clear the "Fetching..." message
            if self.is_first_chunk:
                # Remove the last line which contains "[Fetching DITA's response...]"
                current_html = self.chat_output.toHtml()
                # Find and remove the fetching message
                if "[Fetching DITA's response...]" in current_html:
                    lines = current_html.split('<br>')
                    # Remove the line containing the fetching message
                    lines = [line for line in lines if "[Fetching DITA's response...]" not in line]
                    self.chat_output.setHtml('<br>'.join(lines))
                
                # Add DITA label
                self.chat_output.append("<b>DITA:</b> ")
                self.is_first_chunk = False
            
            # Accumulate the response
            self.response_buffer += chunk
            
            # Format and display the accumulated text
            formatted_text = DitaWorker.smart_format_text(self.response_buffer)
            
            # Get current content and find where DITA's response starts
            current_html = self.chat_output.toHtml()
            dita_marker = "<b>DITA:</b> "
            
            if dita_marker in current_html:
                # Split at the DITA marker and replace everything after it
                parts = current_html.rsplit(dita_marker, 1)
                if len(parts) == 2:
                    # Reconstruct with the formatted response
                    new_html = parts[0] + dita_marker + formatted_text
                    self.chat_output.setHtml(new_html)
            else:
                # Fallback: just append the formatted chunk
                cursor = self.chat_output.textCursor()
                cursor.movePosition(cursor.MoveOperation.End)
                cursor.insertHtml(formatted_text)
                self.chat_output.setTextCursor(cursor)
            
            # Ensure the latest text is visible
            self.chat_output.ensureCursorVisible()

        except Exception as e:
            logging.error(f"update_chat error: {e}")
            self.chat_output.append("[Error displaying response]")

    @pyqtSlot()
    def on_finished(self):
        """Handle worker thread completion."""
        self.chat_output.append("<br><hr style='border:1px solid #eee;'><br>")
        self.send_button.setEnabled(True)

        # Stop and hide loading indicator
        self.loading_timer.stop()
        self.loading_label.clear()
        
        # Reset the response buffer
        self.response_buffer = ""

        logging.info("Response streaming finished.")

    def on_finished_log(self, question):
        """Log AI response after it finishes."""
        response_html = self.chat_output.toHtml()
        level = self.level_combo.currentText()
        track = self.track_combo.currentText()
        log_interaction(question, response_html, "ai", level, track)
        self.on_finished()

    # =====================================================
    #  Loading Animation
    # =====================================================
    def animate_loading(self):
        """Animate the 'DITA is thinking...' text."""
        dots = '.' * (self.loading_step % 4)
        self.loading_label.setText(f"DITA is thinking{dots}")
        self.loading_step += 1

    # =====================================================
    #  Close App Cleanly
    # =====================================================
    def closeEvent(self, event):
        """Gracefully stop worker thread on exit."""
        if self.worker and self.worker.isRunning():
            self.worker.stop_flag = True
            self.worker.wait(1000)
        self.loading_timer.stop()
        logging.info("Application closed.")
        event.accept()