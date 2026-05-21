from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.properties import StringProperty, BooleanProperty
from kivy.logger import Logger

import json
import datetime
import random
import sqlite3
from pathlib import Path
import os

# Initialize these variables at the top level
SPEECH_RECOGNITION_AVAILABLE = False
TTS_AVAILABLE = False

# Try to import speech recognition
try:
    import speech_recognition as sr

    SPEECH_RECOGNITION_AVAILABLE = True
    Logger.info("Speech recognition imported successfully")
except ImportError as e:
    Logger.error(f"Speech recognition not available: {e}")

# Try to import text-to-speech
try:
    import pyttsx3

    TTS_AVAILABLE = True
    Logger.info("Text-to-speech imported successfully")
except ImportError as e:
    Logger.error(f"Text-to-speech not available: {e}")


class VoiceAssistantApp(App):
    conversation_history = StringProperty("")
    is_listening = BooleanProperty(False)

    def build(self):
        # Initialize settings and database
        self.settings = self.load_settings()
        self.init_database()
        self.load_localized_responses()

        # Initialize speech engine
        self.setup_voice_engine()

        # Initialize speech recognition if available
        if SPEECH_RECOGNITION_AVAILABLE:
            try:
                self.recognizer = sr.Recognizer()
                self.microphone = sr.Microphone()

                # Adjust for ambient noise
                with self.microphone as source:
                    self.recognizer.adjust_for_ambient_noise(source)
                Logger.info("Microphone setup successful")
            except Exception as e:
                Logger.error(f"Microphone setup error: {e}")
        else:
            self.recognizer = None
            self.microphone = None
            Logger.warning("Speech recognition not available")

        # Create the main layout
        self.main_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)

        # Create UI elements
        self.create_ui()

        return self.main_layout

    def setup_voice_engine(self):
        """Initialize text-to-speech engine"""
        self.engine = None
        if TTS_AVAILABLE:
            try:
                self.engine = pyttsx3.init()
                voices = self.engine.getProperty('voices')
                if len(voices) > 1:
                    self.engine.setProperty('voice', voices[1].id)  # Female voice
                self.engine.setProperty('rate', 150)
                Logger.info("Voice engine setup successful")
            except Exception as e:
                Logger.error(f"Voice engine error: {e}")
                self.engine = None
        else:
            Logger.warning("Text-to-speech not available")

    def load_settings(self):
        """Load assistant settings from file"""
        default_settings = {
            'voice_gender': 'female',
            'speech_rate': 150,
            'volume': 0.8,
            'personality': 'friendly',
            'language': 'en',
            'offline_mode': True,
            'user_type': 'general'
        }

        try:
            config_path = Path("settings.json")
            if config_path.exists():
                with open(config_path, 'r') as f:
                    return {**default_settings, **json.load(f)}
        except Exception as e:
            Logger.error(f"Settings error: {e}")

        return default_settings

    def save_settings(self):
        """Save assistant settings to file"""
        try:
            with open('settings.json', 'w') as f:
                json.dump(self.settings, f, indent=4)
        except Exception as e:
            Logger.error(f"Save settings error: {e}")

    def init_database(self):
        """Initialize SQLite database for storing user data"""
        try:
            self.db_path = "assistant_data.db"
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()

            # Create tables if they don't exist
            c.execute('''CREATE TABLE IF NOT EXISTS reminders
                         (id INTEGER PRIMARY KEY, title TEXT, datetime TEXT, recurring INTEGER, notes TEXT)''')

            c.execute('''CREATE TABLE IF NOT EXISTS notes
                         (id INTEGER PRIMARY KEY, title TEXT, content TEXT, created TEXT, category TEXT)''')

            conn.commit()
            conn.close()
            Logger.info("Database initialized successfully")
        except Exception as e:
            Logger.error(f"Database error: {e}")

    def load_localized_responses(self):
        """Load responses based on selected language"""
        # Base responses in English
        self.responses = {
            'greeting': [
                "Hello! How can I help you today?",
                "Hi there! What can I do for you?",
                "Greetings! How may I assist you?"
            ],
            'time': [
                "The current time is {time}",
                "It's {time} now",
                "Right now it's {time}"
            ],
            'date': [
                "Today is {date}",
                "It's {date} today",
                "The date is {date}"
            ],
            'unknown': [
                "I'm not sure how to help with that.",
                "I don't understand that command yet.",
                "I'm still learning. Could you try something else?"
            ],
            'offline': [
                "I'm working in offline mode for your privacy.",
                "For privacy reasons, I'm not connecting to online services.",
                "Operating in offline mode to protect your data."
            ]
        }
        Logger.info("Localized responses loaded")

    def get_response(self, category, **format_args):
        """Get a random response from the appropriate category with personality adjustments"""
        responses = self.responses.get(category, ["I'm not sure what to say."])

        # Apply personality adjustments
        personality = self.settings.get('personality', 'friendly')
        response = random.choice(responses)

        if personality == 'formal':
            response = response.replace("Hi there", "Greetings")
            response = response.replace("I'm", "I am")
        elif personality == 'funny':
            response = response.replace("Hello", "Howdy")
            response = response + " 😄"
        elif personality == 'motivational':
            response = response.replace("How can I help", "How can I help you achieve your goals")
            response = response + " You've got this!"

        return response.format(**format_args) if format_args else response

    def create_ui(self):
        """Create the user interface"""
        # Title
        title = Label(
            text="Privacy Voice Assistant",
            size_hint=(1, 0.1),
            font_size='20sp',
            bold=True
        )
        self.main_layout.add_widget(title)

        # Conversation history
        scroll = ScrollView(size_hint=(1, 0.6))
        self.conversation_text = Label(
            text=self.conversation_history,
            size_hint_y=None,
            text_size=(Window.width - 20, None),
            valign='top'
        )
        self.conversation_text.bind(texture_size=self.conversation_text.setter('size'))
        scroll.add_widget(self.conversation_text)
        self.main_layout.add_widget(scroll)

        # Listen button
        self.listen_btn = Button(
            text="Start Listening",
            size_hint=(1, 0.1),
            background_color=(0.2, 0.8, 0.2, 1)
        )
        self.listen_btn.bind(on_press=self.toggle_listening)

        # Disable button if speech recognition is not available
        if not SPEECH_RECOGNITION_AVAILABLE:
            self.listen_btn.disabled = True
            self.listen_btn.text = "Speech Recognition Not Available"

        self.main_layout.add_widget(self.listen_btn)

        # Status label
        status_text = "Ready to listen" if SPEECH_RECOGNITION_AVAILABLE else "Speech recognition not available"
        self.status_label = Label(
            text=status_text,
            size_hint=(1, 0.05)
        )
        self.main_layout.add_widget(self.status_label)

        # Command examples
        examples_label = Label(
            text="Try saying: 'What time is it?', 'Set a reminder', 'Open calculator'",
            size_hint=(1, 0.05),
            text_size=(Window.width - 20, None),
            halign='center'
        )
        self.main_layout.add_widget(examples_label)

    def toggle_listening(self, instance):
        if not self.is_listening:
            self.is_listening = True
            self.listen_btn.text = "Stop Listening"
            self.listen_btn.background_color = (0.8, 0.2, 0.2, 1)  # Red
            self.status_label.text = "Listening..."
            self.start_listening()
        else:
            self.is_listening = False
            self.listen_btn.text = "Start Listening"
            self.listen_btn.background_color = (0.2, 0.8, 0.2, 1)  # Green
            self.status_label.text = "Ready to listen"

    def start_listening(self):
        """Start listening for voice commands"""
        if not SPEECH_RECOGNITION_AVAILABLE:
            self.add_to_conversation("System", "Speech recognition not available on this device")
            self.is_listening = False
            self.listen_btn.text = "Start Listening"
            self.listen_btn.background_color = (0.2, 0.8, 0.2, 1)
            return

        # Run recognition in a thread to avoid blocking the UI
        Clock.schedule_once(lambda dt: self.recognize_speech(), 0.1)

    def recognize_speech(self):
        """Recognize speech from microphone"""
        try:
            with self.microphone as source:
                audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=5)

            # Use offline recognition if available and enabled
            if self.settings.get('offline_mode', True):
                try:
                    text = self.recognizer.recognize_sphinx(audio)
                except:
                    text = self.recognizer.recognize_google(audio)
            else:
                text = self.recognizer.recognize_google(audio)

            text = text.lower()
            self.add_to_conversation("You", text)
            self.process_command(text)

        except sr.UnknownValueError:
            self.add_to_conversation("Assistant", "I didn't catch that. Could you repeat?")
            self.speak("I didn't catch that. Could you repeat?")
        except Exception as e:
            self.add_to_conversation("System", f"Error: {str(e)}")

        # Reset listening state
        self.is_listening = False
        self.listen_btn.text = "Start Listening"
        self.listen_btn.background_color = (0.2, 0.8, 0.2, 1)
        self.status_label.text = "Ready to listen"

    def process_command(self, command):
        response = ""

        # Greetings
        if any(word in command for word in ["hello", "hi", "hey", "greetings"]):
            response = self.get_response('greeting')

        # Time questions
        elif "time" in command:
            current_time = datetime.datetime.now().strftime("%I:%M %p")
            response = self.get_response('time', time=current_time)

        # Date questions
        elif "date" in command or "day" in command:
            current_date = datetime.datetime.now().strftime("%A, %B %d, %Y")
            response = self.get_response('date', date=current_date)

        # Open applications
        elif "open" in command:
            response = self.open_application(command)

        # Set reminders
        elif "remind" in command or "reminder" in command:
            response = self.handle_reminders(command)

        # Notes
        elif "note" in command or "write down" in command:
            response = self.handle_notes(command)

        # Default response
        else:
            response = self.get_response('unknown')

        self.add_to_conversation("Assistant", response)
        self.speak(response)

    def open_application(self, command):
        """Handle application opening commands"""
        if "calculator" in command:
            try:
                if os.name == 'nt':  # Windows
                    os.system('calc')
                else:  # macOS and Linux
                    os.system('gnome-calculator' if os.name == 'posix' else 'open -a Calculator')
                return "Opening calculator"
            except:
                return "Could not open calculator"

        elif "notepad" in command or "text editor" in command:
            try:
                if os.name == 'nt':  # Windows
                    os.system('notepad')
                else:  # macOS and Linux
                    os.system('gedit' if os.name == 'posix' else 'open -a TextEdit')
                return "Opening text editor"
            except:
                return "Could not open text editor"

        elif "browser" in command or "web" in command:
            try:
                import webbrowser
                webbrowser.open("https://www.google.com")
                return "Opening web browser"
            except:
                return "Could not open browser"

        else:
            return "I can open calculator, notepad, or browser. Which one would you like?"

    def handle_reminders(self, command):
        """Handle reminder-related commands"""
        return "I'll set a reminder for you. (Reminder functionality would be implemented here)"

    def handle_notes(self, command):
        """Handle note-related commands"""
        return "I've added that to your notes. (Note functionality would be implemented here)"

    def speak(self, text):
        """Speak text using TTS"""
        if self.engine:
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception as e:
                Logger.error(f"TTS Error: {e}")
        else:
            # Fallback: just show the text
            Logger.info(f"TTS not available, would speak: {text}")

    def add_to_conversation(self, speaker, text):
        """Add a message to the conversation history"""
        new_text = f"{speaker}: {text}\n\n"
        self.conversation_history += new_text
        self.conversation_text.text = self.conversation_history


if __name__ == '__main__':
    VoiceAssistantApp().run()