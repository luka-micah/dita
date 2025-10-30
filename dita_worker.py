import logging
import re
import time

from PyQt6.QtCore import QThread, pyqtSignal
from openai_client import client

# -----------------------
# Worker for API calls
# -----------------------
class DitaWorker(QThread):
    """Handles background AI calls and streams responses to the UI."""

    text_chunk = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, messages):
        super().__init__()
        self.messages = messages
        self.stop_flag = False
        self.accumulated_text = ""  # Buffer to accumulate text for better formatting

    def run(self):
        """Stream responses from AI with retry logic."""
        logging.info("Starting API thread for DITA response.")
        max_attempts = 3

        for attempt in range(1, max_attempts + 1):
            try:
                # ✅ Stream AI response
                stream = client.chat.completions.create(
                    model="deepseek/deepseek-chat",
                    messages=self.messages,
                    stream=True,
                )

                for chunk in stream:
                    if self.stop_flag:
                        break

                    delta = getattr(chunk.choices[0], "delta", None)
                    if not delta:
                        continue

                    content = getattr(delta, "content", "")
                    if content:
                        # Accumulate text and emit when we have complete words/sentences
                        self.accumulated_text += content
                        
                        # Emit when we have a space, punctuation, or newline (natural break points)
                        if any(char in content for char in [' ', '.', '!', '?', ',', '\n', ':', ';']):
                            self.text_chunk.emit(self.accumulated_text)
                            self.accumulated_text = ""

                # Emit any remaining text
                if self.accumulated_text:
                    self.text_chunk.emit(self.accumulated_text)
                    self.accumulated_text = ""

                break  # success → exit retry loop

            except Exception as e:
                logging.error(f"Attempt {attempt} failed: {e}")
                if attempt == max_attempts:
                    self.text_chunk.emit(
                        "<br><b>[Error]</b> Unable to get a response. Please try again later."
                    )
                else:
                    time.sleep(2 ** attempt)

        logging.info("Response streaming finished.")
        self.finished.emit()

    # ----------------------------------------
    # Smart text formatting (STATIC METHOD)
    # ----------------------------------------
    @staticmethod
    def smart_format_text(text: str) -> str:
        """Beautify AI text output with improved formatting."""
        try:
            # Step 0: If text already contains HTML tags, return as-is to avoid double processing
            if '<br>' in text or '<b>' in text:
                return text
            
            # Step 1: Fix camelCase and PascalCase words that should be separated
            # Handle cases like "computerScience" -> "computer Science"
            text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
            
            # Handle acronyms followed by words like "ITConsultant" -> "IT Consultant"
            text = re.sub(r'([A-Z]{2,})([A-Z][a-z])', r'\1 \2', text)
            
            # Step 2: Fix specific patterns where words are glued
            # Fix patterns like "isA" -> "is A", "ofComputers" -> "of Computers"
            text = re.sub(r'\b(is|of|in|at|on|by|to|from|with|for|and|or|the|a|an)([A-Z])', r'\1 \2', text, flags=re.IGNORECASE)
            
            # Step 3: Handle markdown bold text
            text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
            
            # Step 4: Handle markdown headers
            text = re.sub(r'^###\s*(.+)$', r'<br><b>\1</b><br>', text, flags=re.MULTILINE)
            text = re.sub(r'^##\s*(.+)$', r'<br><b>\1</b><br>', text, flags=re.MULTILINE)
            text = re.sub(r'^#\s*(.+)$', r'<br><b>\1</b><br>', text, flags=re.MULTILINE)
            
            # Step 5: Handle lists
            text = re.sub(r'^[-*]\s+(.+)$', r'<br>• \1', text, flags=re.MULTILINE)
            text = re.sub(r'^\d+\.\s+(.+)$', r'<br>• \1', text, flags=re.MULTILINE)
            
            # Step 6: Add proper spacing after punctuation if missing
            text = re.sub(r'([.,!?;:])([A-Za-z])', r'\1 \2', text)
            
            # Step 7: Add line breaks for better readability
            # Add double line break after sentences that end with period, exclamation, or question mark
            text = re.sub(r'([.!?])\s+', r'\1<br><br>', text)
            
            # Step 8: Clean up excessive whitespace and line breaks
            text = re.sub(r'\s{2,}', ' ', text)
            text = re.sub(r'(<br>\s*){3,}', '<br><br>', text)
            
            # Step 9: Fix common spacing issues around punctuation
            text = re.sub(r'\s+([.,!?;:])', r'\1', text)
            
            # Step 10: Handle parentheses with proper spacing
            text = re.sub(r'\(\s+', '(', text)
            text = re.sub(r'\s+\)', ')', text)
            
            # Step 11: Ensure first letter is capitalized
            text = text.strip()
            if text and text[0].islower():
                text = text[0].upper() + text[1:]
            
            return text

        except Exception as e:
            logging.warning(f"smart_format_text error: {e}")
            return text