import tkinter as tk
from PIL import Image, ImageTk


class KeyboardFlasher:
    def __init__(self, root, image_path):
        self.root = root
        self.root.title("AITraining page")

        # Load the keyboard image
        try:
            self.original_image = Image.open(image_path)
            self.tk_image = ImageTk.PhotoImage(self.original_image)
        except Exception as e:
            print(f"Unable to load the image: {e}")
            return

        # Create the main frame
        self.main_frame = tk.Frame(root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Create a Canvas to display the keyboard image
        self.canvas = tk.Canvas(
            self.main_frame,
            width=self.original_image.width,
            height=self.original_image.height,
            bg='white'
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)

        # Create the button panel (now placed below the image)
        self.button_frame = tk.Frame(self.main_frame)
        self.button_frame.pack(fill=tk.X, pady=10)

        # Flicker parameters
        self.current_flash_params = None
        self.after_id = None
        self.rectangle_visible = False
        self.white_rectangle = None

        # Predefined key parameters
        self.KEY_PARAMS = {
            "ESC": {"rect_x": 5, "rect_y": 20, "rect_width": 100, "rect_height": 80, "flash_freq": 8.6},
            "DELETE": {"rect_x": 1610, "rect_y": 20, "rect_width": 170, "rect_height": 80, "flash_freq": 11.8},
            "Q": {"rect_x": 175, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 8},
            "W": {"rect_x": 285, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 9},
            "E": {"rect_x": 405, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 10},
            "R": {"rect_x": 520, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 11},
            "T": {"rect_x": 630, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 12},
            "Y": {"rect_x": 745, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 13},
            "U": {"rect_x": 850, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 14},
            "I": {"rect_x": 975, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 15},
            "O": {"rect_x": 1090, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 8.8},
            "P": {"rect_x": 1210, "rect_y": 110, "rect_width": 100, "rect_height": 80, "flash_freq": 9.8},
            "A": {"rect_x": 230, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 8.2},
            "S": {"rect_x": 340, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 9.2},
            "D": {"rect_x": 460, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 10.2},
            "F": {"rect_x": 575, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 11.2},
            "G": {"rect_x": 690, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 12.2},
            "H": {"rect_x": 805, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 13.2},
            "J": {"rect_x": 920, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 14.2},
            "K": {"rect_x": 1035, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 15.2},
            "L": {"rect_x": 1150, "rect_y": 200, "rect_width": 100, "rect_height": 80, "flash_freq": 10.8},
            "ENT": {"rect_x": 1500, "rect_y": 200, "rect_width": 270, "rect_height": 80, "flash_freq": 11.6},
            "Z": {"rect_x": 290, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 9.4},
            "X": {"rect_x": 405, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 10.4},
            "C": {"rect_x": 520, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 11.4},
            "V": {"rect_x": 635, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 12.4},
            "B": {"rect_x": 750, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 13.4},
            "N": {"rect_x": 865, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 14.4},
            "M": {"rect_x": 980, "rect_y": 290, "rect_width": 100, "rect_height": 80, "flash_freq": 15.4},
            "SPACE": {"rect_x": 460, "rect_y": 380, "rect_width": 620, "rect_height": 80, "flash_freq": 10.6},
        }

        # Create the key buttons
        self.create_key_buttons()

    def create_key_buttons(self):
        """Create all key buttons"""
        # First row of buttons (ESC and DEL)
        row1_frame = tk.Frame(self.button_frame)
        row1_frame.pack(fill=tk.X, pady=2)

        # ESCButton
        tk.Button(row1_frame, text="ESC", width=5, command=lambda: self.flash_key("ESC")).pack(side=tk.LEFT, padx=2)

        # Add spacing so the DEL button aligns with the P button
        spacer = tk.Frame(row1_frame, width=18 * 9)  # 9key widths
        spacer.pack(side=tk.LEFT)

        # DELbutton (located directly above the P button)
        tk.Button(row1_frame, text="DEL", width=5, command=lambda: self.flash_key("DELETE")).pack(side=tk.LEFT, padx=2)

        # Letter buttons - QWERTY row
        row2_frame = tk.Frame(self.button_frame)
        row2_frame.pack(fill=tk.X, pady=2)
        for key in "QWERTYUIOP":
            tk.Button(row2_frame, text=key, width=3, command=lambda k=key: self.flash_key(k)).pack(side=tk.LEFT, padx=1)

        # Letter buttons - ASDF row
        row3_frame = tk.Frame(self.button_frame)
        row3_frame.pack(fill=tk.X, pady=2)
        for key in "ASDFGHJKL":
            tk.Button(row3_frame, text=key, width=3, command=lambda k=key: self.flash_key(k)).pack(side=tk.LEFT, padx=1)
        tk.Button(row3_frame, text="ENT", width=3, command=lambda: self.flash_key("ENT")).pack(side=tk.LEFT, padx=1)

        # Letter buttons - ZXCV row
        row4_frame = tk.Frame(self.button_frame)
        row4_frame.pack(fill=tk.X, pady=2)
        for key in "ZXCVBNM":
            tk.Button(row4_frame, text=key, width=3, command=lambda k=key: self.flash_key(k)).pack(side=tk.LEFT, padx=1)

        # Space bar (shrunk to the width of 6 letter keys, placed directly below V)
        row5_frame = tk.Frame(self.button_frame)
        row5_frame.pack(fill=tk.X, pady=2)

        # Add left padding so the SPACE key sits directly below V
        left_pad = tk.Frame(row5_frame, width=18 * 3)  # 6key widths (3 letter keys+3letter keys)
        left_pad.pack(side=tk.LEFT)

        tk.Button(row5_frame, text="SPACE", width=18, command=lambda: self.flash_key("SPACE")).pack(side=tk.LEFT)

    def flash_key(self, key_name):
        """Show a blinking rectangle at the specified key position"""
        if key_name not in self.KEY_PARAMS:
            print(f"Invalid key name: {key_name}")
            return

        # Stop the current flicker
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

        # Remove the existing rectangle
        if self.white_rectangle:
            self.canvas.delete(self.white_rectangle)
            self.white_rectangle = None

        # Get new parameters
        params = self.KEY_PARAMS[key_name]
        self.current_flash_params = params

        # Create a new rectangle
        self.white_rectangle = self.canvas.create_rectangle(
            params["rect_x"], params["rect_y"],
            params["rect_x"] + params["rect_width"], params["rect_y"] + params["rect_height"],
            fill="white", outline="white", state="hidden"
        )

        # Start flickering
        self.rectangle_visible = False
        self.start_flashing(params["flash_freq"])

    def start_flashing(self, flash_freq):
        """Start the flicker effect"""
        interval = int(1000 / (2 * flash_freq))  # ms
        self.toggle_rectangle(interval)

    def toggle_rectangle(self, interval):
        """Toggle rectangle visibility"""
        if self.white_rectangle:
            if self.rectangle_visible:
                self.canvas.itemconfig(self.white_rectangle, state="hidden")
            else:
                self.canvas.itemconfig(self.white_rectangle, state="normal")

            self.rectangle_visible = not self.rectangle_visible
            self.after_id = self.root.after(interval, lambda: self.toggle_rectangle(interval))


def main():
    root = tk.Tk()
    # Replace with your keyboard image path
    image_path = r"..\data\keyboard.jpeg"
    app = KeyboardFlasher(root, image_path)
    root.mainloop()


if __name__ == "__main__":
    main()