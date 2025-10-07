import sys
from openai import OpenAI
from occupation import occupations
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTreeWidget, QTreeWidgetItem, QTextEdit, QLineEdit,
)
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtCore import Qt, QThread, pyqtSignal


# OpenAI API Configuration
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key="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",
)

# Color Scheme & Styling based on the school's color
PRIMARY_COLOR = "#1E1E2E"  # dark blue
SECONDARY_COLOR = "#FFD700"
TEXT_COLOR = "#FFFFFF"
BORDER_COLOR = "#44475A"
BUTTON_HOVER = "#E5C100"
INPUT_BG = "#2E2E3E"


class DITAThread(QThread):
    response_signal = pyqtSignal(str)

    def __init__(self, question):
        super().__init__()
        self.question = question

    def run(self):
        response_stream = client.chat.completions.create(
            model="deepseek/deepseek-chat-v3-0324:free",
            messages=[
                {"role": "system", "content": "Always respond using HTML formatting. DO NOT use markdown. Provide detailed career guidance with the following structure:\n\n"
                 "<b>Overview</b><br><br>"
                 "Provide a brief introduction to the career or field.<br><br>"
                 "<b>Duration of Study</b><br><br>"
                 "State the average number of years required to complete the course.<br><br>"
                 "<b>Specialties and Branches</b><br><br>"
                 "List major branches or specializations within the career field.<br><br>"
                 "<b>Key Aspects of the Career</b><br><br>"
                 "Highlight essential elements such as advantages, disadvantages, job roles, responsibilities, and skills required.<br><br>"
                 "<b>Subject Combination</b><br><br>"
                 "Mention the key subjects required at high school level.<br><br>"
                 "<b>Guidance for Decision-Making</b><br><br>"
                 "Provide insights on factors students should consider and add a conclusion."},
                {"role": "user", "content": self.question}
            ],
            temperature =0.0,
            stream=True  # Enable streaming
        )

        response_text = ""
        for chunk in response_stream:
            if chunk.choices and chunk.choices[0].delta.content:
                chunk_text = chunk.choices[0].delta.content
                response_text += chunk_text
                self.response_signal.emit(chunk_text)  # Send each chunk as received
        
        # Once all chunks are received, emit the full response
        if not response_text.startswith("<b>"):
            response_text = f"<b>DITA:</b> {response_text}"
        self.response_signal.emit(response_text)  # Emit full response
 


class CareerGuidanceApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BHS CAREER GUIDANCE SYSTEM")
        self.setGeometry(100, 100, 900, 550)
        self.setStyleSheet(f"background-color: {PRIMARY_COLOR};")
        
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()
        left_layout = QVBoxLayout()
        right_layout = QVBoxLayout()
        
        # Career Options Section
        self.career_label = QLabel("Career Options")
        self.career_label.setFont(QFont("Poppins", 16, QFont.Weight.Bold))
        self.career_label.setStyleSheet(f"color: {TEXT_COLOR}; margin-bottom: 10px;")
        left_layout.addWidget(self.career_label, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # Search bar for careers
        self.search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search careers...")
        self.search_input.setStyleSheet(f"background-color: {INPUT_BG}; color: {TEXT_COLOR}; padding: 8px; border-radius: 8px;")
        # Connect the returnPressed signal to search_careers
        self.search_input.returnPressed.connect(self.search_careers)
        
        self.search_button = QPushButton("Search")
        self.search_button.setFont(QFont("Poppins", 10))
        self.search_button.setStyleSheet(
            f"background-color: {SECONDARY_COLOR}; color: {PRIMARY_COLOR}; padding: 8px; border-radius: 8px;"
            f"border: none;"
        )
        self.search_button.setFixedWidth(80)
        self.search_button.clicked.connect(self.search_careers)
        self.search_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_button.setStyleSheet(
            "QPushButton:hover { background-color: " + BUTTON_HOVER + "; }"
        )
        
        self.search_layout.addWidget(self.search_input)
        self.search_layout.addWidget(self.search_button)
        left_layout.addLayout(self.search_layout)
        
        self.career_tree = QTreeWidget()
        self.career_tree.setHeaderHidden(True)  # Hide the header
        self.career_tree.setStyleSheet(f"background-color: {INPUT_BG}; color: {TEXT_COLOR}; border-radius: 8px; padding: 5px;")
        
        # Populate the tree with occupations (sorted alphabetically)
        self.all_occupations = occupations
        self.populate_career_tree(self.all_occupations)
        left_layout.addWidget(self.career_tree)
        
        # DITA Section
        self.chat_label = QLabel("Ask DITA")
        self.chat_label.setFont(QFont("Poppins", 16, QFont.Weight.Bold))
        self.chat_label.setStyleSheet(f"color: {TEXT_COLOR}; margin-bottom: 10px;")
        right_layout.addWidget(self.chat_label, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # Environment where responses are displayed
        self.chat_output = QTextEdit()
        self.chat_output.setReadOnly(True)
        self.chat_output.setStyleSheet(f"background-color: {INPUT_BG}; color: {TEXT_COLOR}; padding: 10px; border-radius: 8px;")
        self.chat_output.setHtml("")  # Ensure HTML rendering
        right_layout.addWidget(self.chat_output)
        
        # Section for typing career related questions
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Ask a question about careers...")
        self.chat_input.setStyleSheet(f"background-color: {INPUT_BG}; color: {TEXT_COLOR}; padding: 8px; border-radius: 8px;")
        self.chat_input.returnPressed.connect(self.get_chatbot_response)  # Enable Enter key functionality
        right_layout.addWidget(self.chat_input)
        
        # Ask Button
        self.ask_button = QPushButton("Ask")
        self.ask_button.setFont(QFont("Poppins", 12, QFont.Weight.Bold))
        self.ask_button.setStyleSheet(
            f"background-color: {SECONDARY_COLOR}; color: {PRIMARY_COLOR}; padding: 8px; border-radius: 8px;"
            f"border: none;"
        )
        self.ask_button.setFixedWidth(100)
        self.ask_button.clicked.connect(self.get_chatbot_response)
        self.ask_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ask_button.setStyleSheet(
            "QPushButton:hover { background-color: " + BUTTON_HOVER + "; }"
        )
        right_layout.addWidget(self.ask_button, alignment=Qt.AlignmentFlag.AlignCenter)
        
        main_layout.addLayout(left_layout, stretch=3)
        main_layout.addLayout(right_layout, stretch=2)
        self.setLayout(main_layout)

    def populate_career_tree(self, occupations_list):
        """Populate the career tree with the given list of occupations"""
        self.career_tree.clear()
        for occupation in occupations_list:
            parent_item = QTreeWidgetItem([occupation["title"]])
            child_item = QTreeWidgetItem([occupation["description"]])
            parent_item.addChild(child_item)
            self.career_tree.addTopLevelItem(parent_item)

    def search_careers(self):
        """Filter careers based on search text"""
        search_text = self.search_input.text().strip().lower()
        if not search_text:
            # If search is empty, show all occupations
            self.populate_career_tree(self.all_occupations)
            return
        
        filtered_occupations = [
            occ for occ in self.all_occupations 
            if search_text in occ["title"].lower() or search_text in occ["description"].lower()
        ]
        self.populate_career_tree(filtered_occupations)

    def get_chatbot_response(self):
        question = self.chat_input.text().strip()
        if question:
            self.chat_output.append(f"<b>You:</b> {question}<br><br>")
            self.chat_input.clear()

            self.chat_thread = DITAThread(question)
            self.chat_thread.response_signal.connect(self.update_chat_stream)
            self.chat_thread.start()


    def update_chat_stream(self, full_response):
        self.chat_output.insertHtml(full_response)  # Set the entire response in one go
        self.chat_output.ensureCursorVisible()  # Auto-scroll to the latest response




if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CareerGuidanceApp()
    window.show()
    sys.exit(app.exec())