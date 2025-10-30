"""
main.py

DITA — Digital Intelligent Teaching Assistant

Author: (DITA project, Baptist High School Jos)
"""

import sys

from PyQt6.QtWidgets import QApplication
from career_guidance_app import CareerGuidanceApp

# -----------------------
# Application Entry Point
# -----------------------
def main():
    """Run the DITA application."""
    app = QApplication(sys.argv)
    window = CareerGuidanceApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
