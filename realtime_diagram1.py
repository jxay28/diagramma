"""
Comprehensive diagram editor with a professional GUI.

This program allows you to build flow diagrams using simple
plaintext syntax or via a point‑and‑click interface. Nodes
and edges can be created and edited without writing syntax.

Features:
  • Real‑time rendering of diagrams using Graphviz.
  • Global settings for default node shape and colour.
  • Optional automatic Start/End nodes.
  • Export diagrams as PNG, PDF, CSV, and SVG files.
  • Import diagram definitions from text or CSV files.
  • Visual node editor to modify shape, fill, and outline colours.
  • Visual link creator: choose two nodes to connect without typing.
  • Sidebar listing all nodes present in the diagram with a quick
    editor launcher and node operations.

The application is built with Tkinter for the interface and
Graphviz for diagram rendering. It is intended as a self‑contained
desktop tool—no external dependencies beyond `graphviz` and
`Pillow` (for image handling) are required.
"""

import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox
from graphviz import Digraph
from PIL import Image, ImageTk
import os

# =========================================================
# Theme definitions
# =========================================================
# To give the application a modern "AutoCAD" feel we define
# a dark palette and a handful of helper functions for styling
# widgets. If you wish to customise the look further, adjust
# these constants. The accent colour is used for button backgrounds
# and listbox selection highlights.

BG_COLOUR: str = "#1e1e1e"        # main application background
PANEL_COLOUR: str = "#2d2d2d"    # panels and toolbars
FG_COLOUR: str = "#ffffff"        # default foreground (text) colour
ACCENT_COLOUR: str = "#007acc"    # accent colour for buttons and selections
ACCENT_HOVER: str = "#3399ff"     # hover/active colour for buttons

def style_button(button: tk.Button, *, bg: str = ACCENT_COLOUR,
                 fg: str = FG_COLOUR, hover: str = ACCENT_HOVER) -> None:
    """Apply a consistent style to a Tkinter button.

    Buttons are given a flat appearance with the accent colour
    background. The hover parameter controls the activebackground.
    """
    button.configure(bg=bg, fg=fg, activebackground=hover,
                     activeforeground=fg, relief="flat", bd=0,
                     highlightthickness=0, padx=6, pady=2)

def style_option_menu(menu: tk.OptionMenu, *, bg: str = PANEL_COLOUR,
                       fg: str = FG_COLOUR) -> None:
    """Apply a consistent style to a Tkinter OptionMenu.

    Option menus consist of a button and an internal menu. Both
    elements are styled to match the dark theme.
    """
    menu.configure(bg=bg, fg=fg, activebackground=bg,
                   activeforeground=fg, highlightthickness=0,
                   relief="flat", bd=0, width=8)
    menu['menu'].configure(bg=bg, fg=fg, activebackground=bg,
                           activeforeground=fg)



# =========================================================
# Temporary directory for rendering images
# =========================================================
TEMP_DIR = ".diagram_temp"
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)


# =========================================================
# Parsing logic
# =========================================================
def parse_text(text: str, default_shape: str, default_color: str,
               auto_start: bool, auto_end: bool):
    """Parse a diagram description into nodes and edges.

    Each line may define an edge ("A > B") or a node with
    attributes ("A [shape=ellipse, fill=red, outline=blue]").

    default_shape and default_color are applied to nodes that
    are referenced but not explicitly defined.
    If auto_start/auto_end are True, nodes named "Start"/"End"
    are created with preset colours.

    Returns a tuple (nodes, edges) where nodes is a dict mapping
    node names to attribute dicts, and edges is a list of tuples
    representing directed edges.
    """
    nodes = {}
    edges = []

    lines = text.splitlines()
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        # Node definition line: contains '[' and no '>'
        if "[" in line and ">" not in line:
            name, _, attr_part = line.partition("[")
            name = name.strip()
            attr_part = attr_part.rstrip("]").strip()
            attrs: dict[str, str] = {}
            for pair in attr_part.split(","):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    key = key.strip()
                    value = value.strip()
                    if key == "shape":
                        attrs["shape"] = value
                    elif key == "fill":
                        attrs["fillcolor"] = value
                        attrs["style"] = "filled"
                    elif key == "outline":
                        attrs["color"] = value
                    elif key == "color":
                        # backward compatibility: colour both fill and outline
                        attrs["fillcolor"] = value
                        attrs["color"] = value
                        attrs["style"] = "filled"
                    elif key in ("fontcolor", "textcolor", "font", "text"):
                        # explicit font colour attribute for the node label
                        attrs["fontcolor"] = value
            # apply defaults if missing
            if "shape" not in attrs:
                attrs["shape"] = default_shape
            if "fillcolor" not in attrs:
                attrs["fillcolor"] = default_color
                attrs["style"] = "filled"
            if "color" not in attrs:
                attrs["color"] = default_color
            nodes[name] = attrs
            continue

        # Edge definition line: contains '>'
        if ">" in line:
            src, _, dst = line.partition(">")
            src = src.strip()
            dst = dst.strip()
            edges.append((src, dst))
            # ensure nodes exist with defaults
            if src not in nodes:
                nodes[src] = {
                    "shape": default_shape,
                    "fillcolor": default_color,
                    "color": default_color,
                    "style": "filled",
                }
            if dst not in nodes:
                nodes[dst] = {
                    "shape": default_shape,
                    "fillcolor": default_color,
                    "color": default_color,
                    "style": "filled",
                }
            continue

    # Add automatic Start/End nodes if requested
    if auto_start:
        nodes["Start"] = {
            "shape": "ellipse",
            "fillcolor": "#00CC00",
            "color": "#006600",
            "style": "filled",
        }
    if auto_end:
        nodes["End"] = {
            "shape": "ellipse",
            "fillcolor": "#CC0000",
            "color": "#660000",
            "style": "filled",
        }

    return nodes, edges


# =========================================================
# Diagram rendering
# =========================================================
def render_diagram(text: str, shape: str, colour: str,
                   direction: str, theme: str,
                   auto_start: bool, auto_end: bool,
                   default_fontcolour: str | None = None) -> str | None:
    """Render the diagram to a PNG and return the file path.

    default_fontcolour specifies a global font colour applied to nodes
    that do not explicitly define a font colour.  If None, a theme‑
    specific default is used (white for dark, black for light).

    Returns None if rendering fails.
    """
    nodes, edges = parse_text(text, shape, colour, auto_start, auto_end)
    dot = Digraph(format="png")
    dot.attr(rankdir=direction)
    # Apply background for dark theme and determine fallback font colours
    if theme == "dark":
        dot.attr(bgcolor="#222222")
        default_theme_font = FG_COLOUR
    else:
        default_theme_font = "#000000"
    # Set default font colour on nodes if not explicitly specified
    for node_name, attrs in nodes.items():
        if "fontcolor" not in attrs:
            if default_fontcolour:
                attrs["fontcolor"] = default_fontcolour
            else:
                attrs["fontcolor"] = default_theme_font
    # Add nodes and edges
    for name, attrs in nodes.items():
        dot.node(name, **attrs)
    for src, dst in edges:
        dot.edge(src, dst)
    # Render to file
    output_path = os.path.join(TEMP_DIR, "preview")
    try:
        dot.render(output_path, cleanup=True)
    except Exception:
        return None
    return output_path + ".png"


# =========================================================
# Node list helper
# =========================================================
def get_nodes_from_text(text: str) -> list[str]:
    """Return a sorted list of unique node names from diagram text."""
    names: set[str] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ">" in line:
            left, _, right = line.partition(">")
            names.add(left.strip())
            names.add(right.strip())
        elif "[" in line:
            name, _, _ = line.partition("[")
            names.add(name.strip())
    return sorted(names)


# =========================================================
# Colour picker helpers
# =========================================================
def pick_colour(variable: tk.StringVar):
    """Open a colour picker and set the selected colour to the variable."""
    colour = colorchooser.askcolor()[1]
    if colour:
        variable.set(colour)


# =========================================================
# Main application class
# =========================================================
class DiagramApp:
    """Main application window for building diagrams."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Diagrammi Evoluti")
        self.root.geometry("800x600")
        # Apply dark background to the entire application
        self.root.configure(bg=BG_COLOUR)

        # Global options variables
        self.shape_var = tk.StringVar(value="box")
        self.colour_var = tk.StringVar(value="lightblue")
        # Font colour for node labels.  We initialise to the default
        # foreground colour (white) for dark mode.  Users can
        # override this via the "Testo" selector in the top panel.
        self.fontcolour_var = tk.StringVar(value=FG_COLOUR)
        self.direction_var = tk.StringVar(value="LR")
        self.theme_var = tk.StringVar(value="dark")  # default to dark theme for AutoCAD feel
        self.realtime_var = tk.BooleanVar(value=True)
        self.auto_start_var = tk.BooleanVar(value=False)
        self.auto_end_var = tk.BooleanVar(value=False)

        # --- top controls panel styled as a dashboard
        # parent panel uses the panel colour
        self.top_panel = tk.Frame(root, bg=PANEL_COLOUR)
        self.top_panel.pack(side="top", fill="x")
        # configure columns for equal distribution.  We add an extra
        # column for the global text colour setting.
        for i in range(8):
            self.top_panel.grid_columnconfigure(i, weight=1)

        # Row 0: labels for settings
        labels = ["Forma", "Colore", "Testo", "Direzione", "Tema", "Avvio", "Fine", "Realtime"]
        for col, text in enumerate(labels):
            tk.Label(self.top_panel, text=text, bg=PANEL_COLOUR, fg=FG_COLOUR).grid(row=0, column=col, pady=(5, 0))

        # Row 1: controls for settings
        # OptionMenus for shape, colour, direction, theme
        shape_menu = tk.OptionMenu(self.top_panel, self.shape_var, "box", "ellipse", "diamond", "circle")
        colour_menu = tk.OptionMenu(self.top_panel, self.colour_var,
                                    "lightblue", "yellow", "red", "green", "orange",
                                    "purple", "pink", "grey", "black", "white",
                                    "gold", "cyan", "brown", "darkgreen", "darkred")
        direction_menu = tk.OptionMenu(self.top_panel, self.direction_var, "LR", "TB", "BT", "RL")
        theme_menu = tk.OptionMenu(self.top_panel, self.theme_var, "light", "dark")

        # Apply styling to option menus
        for menu in (shape_menu, colour_menu, direction_menu, theme_menu):
            style_option_menu(menu, bg=PANEL_COLOUR, fg=FG_COLOUR)

        shape_menu.grid(row=1, column=0, padx=2, pady=2)
        colour_menu.grid(row=1, column=1, padx=2, pady=2)
        # Text colour menu uses the same palette as the fill colour.
        textcolour_menu = tk.OptionMenu(
            self.top_panel, self.fontcolour_var,
            "white", "black", "lightblue", "yellow", "red", "green", "orange",
            "purple", "pink", "grey", "gold", "cyan", "brown", "darkgreen", "darkred"
        )
        style_option_menu(textcolour_menu, bg=PANEL_COLOUR, fg=FG_COLOUR)
        textcolour_menu.grid(row=1, column=2, padx=2, pady=2)
        direction_menu.grid(row=1, column=3, padx=2, pady=2)
        theme_menu.grid(row=1, column=4, padx=2, pady=2)

        # Checkbuttons for Start, End, Realtime
        self.start_chk = tk.Checkbutton(self.top_panel, text="", variable=self.auto_start_var,
                                        bg=PANEL_COLOUR, fg=FG_COLOUR, selectcolor=PANEL_COLOUR,
                                        activebackground=PANEL_COLOUR, activeforeground=FG_COLOUR,
                                        highlightthickness=0, bd=0)
        self.end_chk = tk.Checkbutton(self.top_panel, text="", variable=self.auto_end_var,
                                      bg=PANEL_COLOUR, fg=FG_COLOUR, selectcolor=PANEL_COLOUR,
                                      activebackground=PANEL_COLOUR, activeforeground=FG_COLOUR,
                                      highlightthickness=0, bd=0)
        self.realtime_chk = tk.Checkbutton(self.top_panel, text="", variable=self.realtime_var,
                                           bg=PANEL_COLOUR, fg=FG_COLOUR, selectcolor=PANEL_COLOUR,
                                           activebackground=PANEL_COLOUR, activeforeground=FG_COLOUR,
                                           highlightthickness=0, bd=0)
        self.start_chk.grid(row=1, column=5)
        self.end_chk.grid(row=1, column=6)
        self.realtime_chk.grid(row=1, column=7)

        # Row 2: toolbar for actions
        self.toolbar = tk.Frame(self.top_panel, bg=PANEL_COLOUR)
        # Extend the toolbar across all columns of the top panel
        self.toolbar.grid(row=2, column=0, columnspan=8, pady=(5, 5))

        # Action buttons
        buttons = [
            ("Aggiorna", self.do_update),
            ("PNG", self.save_png),
            ("PDF", self.save_pdf),
            ("SVG", self.save_svg),
            ("CSV", self.save_csv),
            ("Importa", self.import_file)
        ]
        for idx, (label, cmd) in enumerate(buttons):
            btn = tk.Button(self.toolbar, text=label, command=cmd)
            style_button(btn, bg=ACCENT_COLOUR, fg=FG_COLOUR, hover=ACCENT_HOVER)
            btn.grid(row=0, column=idx, padx=4)

        # --- content area: node list, text editor, preview
        self.content_frame = tk.Frame(root, bg=BG_COLOUR)
        self.content_frame.pack(fill="both", expand=True)
        # configure columns
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_columnconfigure(1, weight=2)
        self.content_frame.grid_columnconfigure(2, weight=2)

        # Node list panel
        self.nodes_frame = tk.Frame(self.content_frame, bg=PANEL_COLOUR)
        self.nodes_frame.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
        # Configure the grid so the listbox expands
        self.nodes_frame.grid_rowconfigure(2, weight=1)
        self.nodes_frame.grid_columnconfigure(0, weight=1)
        # Title label
        tk.Label(self.nodes_frame, text="Nodi", bg=PANEL_COLOUR, fg=FG_COLOUR).grid(row=0, column=0, columnspan=2, pady=(4, 0))
        # Buttons for node operations (placed above the list)
        self.nodes_btn_row = tk.Frame(self.nodes_frame, bg=PANEL_COLOUR)
        self.nodes_btn_row.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 4))
        ops = [
            ("Nuovo", self.new_block),
            ("Modifica", self.edit_selected_node),
            ("Duplica", self.duplicate_selected_node),
            ("Elimina", self.delete_selected_node),
            ("Collega", self.open_link_editor)
        ]
        for idx, (label, cmd) in enumerate(ops):
            btn = tk.Button(self.nodes_btn_row, text=label, command=cmd)
            style_button(btn, bg=ACCENT_COLOUR, fg=FG_COLOUR, hover=ACCENT_HOVER)
            btn.pack(side="left", padx=2)
        # container for listbox and its scrollbar on the same row to avoid extra grid columns
        self.list_container = tk.Frame(self.nodes_frame, bg=PANEL_COLOUR)
        self.list_container.grid(row=2, column=0, sticky="nsew", padx=(2, 2), pady=(0, 2))
        self.list_container.grid_rowconfigure(0, weight=1)
        self.list_container.grid_columnconfigure(0, weight=1)

        # listbox with scrollbar packed inside the container
        self.node_list_var = tk.StringVar(value=[])
        self.node_listbox = tk.Listbox(
            self.list_container,
            listvariable=self.node_list_var,
            height=20,
            bg=BG_COLOUR,
            fg=FG_COLOUR,
            selectbackground=ACCENT_COLOUR,
            selectforeground=FG_COLOUR,
            highlightthickness=0,
            bd=0,
            activestyle="none",
        )
        self.node_listbox.pack(side="left", fill="both", expand=True)
        self.node_listbox.bind("<Double-Button-1>", self.on_node_double_click)

        node_scroll = tk.Scrollbar(
            self.list_container,
            command=self.node_listbox.yview,
            orient="vertical",
            bg=PANEL_COLOUR,
            troughcolor=PANEL_COLOUR,
            highlightthickness=0,
            bd=0,
        )
        node_scroll.pack(side="right", fill="y")
        self.node_listbox.config(yscrollcommand=node_scroll.set)

        # Text editor
        self.text_frame = tk.Frame(self.content_frame, bg=PANEL_COLOUR)
        self.text_frame.grid(row=0, column=1, sticky="nsew", padx=2, pady=2)
        self.text = tk.Text(self.text_frame, width=40, height=30, font=("Consolas", 12),
                            bg=BG_COLOUR, fg=FG_COLOUR, insertbackground=FG_COLOUR,
                            selectbackground=ACCENT_COLOUR, selectforeground=FG_COLOUR,
                            highlightthickness=0, bd=0)
        self.text.pack(fill="both", expand=True, padx=0, pady=0)
        self.text.bind("<KeyRelease>", self.on_text_change)

        # Preview panel
        self.preview_frame = tk.Frame(self.content_frame, bg=PANEL_COLOUR)
        self.preview_frame.grid(row=0, column=2, sticky="nsew", padx=2, pady=2)
        self.preview_label = tk.Label(self.preview_frame, bg=BG_COLOUR)
        self.preview_label.pack(padx=10, pady=10, fill="both", expand=True)

        # Initially update preview and node list
        self.do_update()

    # -----------------------------------------------------------------
    # Event handlers
    # -----------------------------------------------------------------
    def do_update(self) -> None:
        """Manually update the preview and node list."""
        self.update_preview()
        self.update_node_list()

    def on_text_change(self, event) -> None:
        """Handle live updating when text changes."""
        if self.realtime_var.get():
            self.do_update()

    def update_preview(self) -> None:
        """Render the current diagram and update the preview display."""
        img_path = render_diagram(
            self.text.get("1.0", tk.END),
            self.shape_var.get(),
            self.colour_var.get(),
            self.direction_var.get(),
            self.theme_var.get(),
            self.auto_start_var.get(),
            self.auto_end_var.get(),
            default_fontcolour=self.fontcolour_var.get(),
        )
        if not img_path or not os.path.exists(img_path):
            return
        img = Image.open(img_path)
        img = img.resize((380, 280))
        photo = ImageTk.PhotoImage(img)
        self.preview_label.config(image=photo)
        self.preview_label.image = photo  # keep reference

    def update_node_list(self) -> None:
        """Refresh the node list side panel based on current diagram."""
        names = get_nodes_from_text(self.text.get("1.0", tk.END))
        # update list variable
        self.node_list_var.set(names)

    def on_node_double_click(self, event) -> None:
        """Double click on a node to edit its attributes."""
        selection = self.node_listbox.curselection()
        if selection:
            node_name = self.node_listbox.get(selection[0])
            self.open_block_editor(node_name)

    # -----------------------------------------------------------------
    # Node operations
    # -----------------------------------------------------------------
    def edit_selected_node(self) -> None:
        selection = self.node_listbox.curselection()
        if selection:
            node_name = self.node_listbox.get(selection[0])
            self.open_block_editor(node_name)
        else:
            messagebox.showinfo("Modifica", "Seleziona un nodo dalla lista.")

    def delete_selected_node(self) -> None:
        """Remove the selected node definition and its edges from text."""
        selection = self.node_listbox.curselection()
        if not selection:
            messagebox.showinfo("Elimina", "Seleziona un nodo dalla lista.")
            return
        node = self.node_listbox.get(selection[0])
        text = self.text.get("1.0", tk.END)
        lines = text.splitlines()
        new_lines = []
        for line in lines:
            clean = line.strip()
            if not clean:
                continue
            # skip node definition line
            if clean.startswith(node + " "):
                continue
            # skip edges where node is src or dst
            if ">" in clean:
                left, _, right = clean.partition(">")
                if left.strip() == node or right.strip() == node:
                    continue
            new_lines.append(line)
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", "\n".join(new_lines) + "\n")
        self.do_update()

    def duplicate_selected_node(self) -> None:
        """Duplicate the selected node definition into a new node."""
        selection = self.node_listbox.curselection()
        if not selection:
            messagebox.showinfo("Duplica", "Seleziona un nodo dalla lista.")
            return
        original = self.node_listbox.get(selection[0])
        # find attributes line
        text = self.text.get("1.0", tk.END)
        lines = text.splitlines()
        attrs_line = None
        for line in lines:
            if line.strip().startswith(original + " ") and "[" in line:
                attrs_line = line
                break
        if attrs_line is None:
            # create default attributes for duplication
            new_def = f"{original}_copia [shape={self.shape_var.get()}, fill={self.colour_var.get()}, outline={self.colour_var.get()}]"
        else:
            # replicate attributes part
            name_part, _, attr_part = attrs_line.partition("[")
            new_name = original + "_copia"
            new_def = f"{new_name} [{attr_part}"
        # insert the new definition at top of text
        self.text.insert("1.0", new_def + "\n")
        self.do_update()

    # -----------------------------------------------------------------
    # Edge creation
    # -----------------------------------------------------------------
    def open_link_editor(self) -> None:
        """Open a dialog to create a new edge between two nodes."""
        nodes = get_nodes_from_text(self.text.get("1.0", tk.END))
        if not nodes:
            messagebox.showinfo("Collegamento", "Nessun nodo disponibile.")
            return
        win = tk.Toplevel(self.root)
        win.title("Nuovo Collegamento")
        win.geometry("300x200")
        tk.Label(win, text="Da:").pack(pady=2)
        src_var = tk.StringVar(value=nodes[0])
        tk.OptionMenu(win, src_var, *nodes).pack()
        tk.Label(win, text="A:").pack(pady=2)
        dst_var = tk.StringVar(value=nodes[0])
        tk.OptionMenu(win, dst_var, *nodes).pack()
        def create_edge():
            src = src_var.get()
            dst = dst_var.get()
            if src and dst:
                # ensure not creating loops maybe allowed? We'll allow loops.
                # insert edge line at end of text
                self.text.insert(tk.END, f"{src} > {dst}\n")
                win.destroy()
                self.do_update()
        tk.Button(win, text="AGGIUNGI", command=create_edge).pack(pady=10)

    # -----------------------------------------------------------------
    # Node and block operations
    # -----------------------------------------------------------------
    def open_block_editor(self, node_name: str | None = None) -> None:
        """Open editor for a specific node. If no node specified, open editor with first available."""
        nodes = get_nodes_from_text(self.text.get("1.0", tk.END))
        if not nodes:
            messagebox.showinfo("Modifica Blocco", "Nessun nodo presente.")
            return
        win = tk.Toplevel(self.root)
        win.title("Modifica Blocco")
        win.geometry("350x450")
        # Determine existing attributes to prefill UI
        current_text = self.text.get("1.0", tk.END)
        current_nodes, _ = parse_text(current_text, self.shape_var.get(), self.colour_var.get(),
                                      self.auto_start_var.get(), self.auto_end_var.get())
        # node selection
        tk.Label(win, text="Blocco:").pack()
        sel_node = tk.StringVar(value=node_name if node_name else nodes[0])
        tk.OptionMenu(win, sel_node, *nodes).pack()
        # shape
        tk.Label(win, text="Forma:").pack()
        # Prefill shape if available
        default_shape = current_nodes.get(sel_node.get(), {}).get("shape", self.shape_var.get())
        sel_shape = tk.StringVar(value=default_shape)
        shape_menu = tk.OptionMenu(win, sel_shape, "box", "ellipse", "diamond", "circle")
        shape_menu.pack()
        # fill
        tk.Label(win, text="Riempimento:").pack()
        default_fill = current_nodes.get(sel_node.get(), {}).get("fillcolor", self.colour_var.get())
        fill_var = tk.StringVar(value=default_fill)
        tk.Entry(win, textvariable=fill_var).pack()
        tk.Button(win, text="Scegli colore", command=lambda: pick_colour(fill_var)).pack()
        # outline
        tk.Label(win, text="Bordo:").pack()
        default_outline = current_nodes.get(sel_node.get(), {}).get("color", self.colour_var.get())
        outline_var = tk.StringVar(value=default_outline)
        tk.Entry(win, textvariable=outline_var).pack()
        tk.Button(win, text="Scegli colore", command=lambda: pick_colour(outline_var)).pack()
        # text colour
        tk.Label(win, text="Colore testo:").pack()
        # Determine default text colour based on existing node or theme
        existing_font = current_nodes.get(sel_node.get(), {}).get("fontcolor")
        if existing_font:
            default_font_colour = existing_font
        else:
            # Use the global default font colour selected in the top panel
            default_font_colour = self.fontcolour_var.get()
        text_var = tk.StringVar(value=default_font_colour)
        tk.Entry(win, textvariable=text_var).pack()
        tk.Button(win, text="Scegli colore", command=lambda: pick_colour(text_var)).pack()

        def apply_changes():
            node = sel_node.get()
            shape = sel_shape.get()
            fill = fill_var.get()
            outline = outline_var.get()
            text_col = text_var.get()
            new_def = f"{node} [shape={shape}, fill={fill}, outline={outline}, fontcolor={text_col}]"
            text = self.text.get("1.0", tk.END)
            lines = text.splitlines()
            updated = False
            for i, line in enumerate(lines):
                stripped = line.strip()
                if stripped.startswith(node + " ") and "[" in stripped:
                    lines[i] = new_def
                    updated = True
                    break
            if not updated:
                lines.insert(0, new_def)
            self.text.delete("1.0", tk.END)
            self.text.insert("1.0", "\n".join(lines) + "\n")
            win.destroy()
            self.do_update()

        tk.Button(win, text="APPLICA", command=apply_changes).pack(pady=10)

    def new_block(self) -> None:
        """Prompt the user for a new block name and create a new node definition."""
        win = tk.Toplevel(self.root)
        win.title("Nuovo Blocco")
        win.geometry("300x200")
        tk.Label(win, text="Nome blocco:").pack()
        name_var = tk.StringVar()
        tk.Entry(win, textvariable=name_var).pack()
        def create_node():
            name = name_var.get().strip()
            if not name:
                return
            # default definition using global shape, colours and theme‑appropriate font colour
            default_font = self.fontcolour_var.get()
            new_line = f"{name} [shape={self.shape_var.get()}, fill={self.colour_var.get()}, outline={self.colour_var.get()}, fontcolor={default_font}]"
            self.text.insert("1.0", new_line + "\n")
            win.destroy()
            self.do_update()
        tk.Button(win, text="CREA", command=create_node).pack(pady=10)

    # -----------------------------------------------------------------
    # File export/import
    # -----------------------------------------------------------------
    def save_png(self) -> None:
        self._save_file(format="png", extension=".png")

    def save_pdf(self) -> None:
        self._save_file(format="pdf", extension=".pdf")

    def save_svg(self) -> None:
        self._save_file(format="svg", extension=".svg")

    def _save_file(self, format: str, extension: str) -> None:
        """Generic file saver for PNG, PDF, SVG formats."""
        text = self.text.get("1.0", tk.END)
        nodes, edges = parse_text(text, self.shape_var.get(), self.colour_var.get(),
                                  self.auto_start_var.get(), self.auto_end_var.get())
        dot = Digraph(format=format)
        dot.attr(rankdir=self.direction_var.get())
        theme = self.theme_var.get()
        # apply background colour for dark theme
        if theme == "dark":
            dot.attr(bgcolor="#222222")
        # ensure a default font colour on export only if not provided
        # Assign a default font colour for nodes lacking one.  Use the
        # global text colour selected in the top panel.  This ensures
        # consistency across exports.  Do not override existing
        # fontcolour attributes.
        default_font = self.fontcolour_var.get()
        for name in nodes:
            if "fontcolor" not in nodes[name]:
                nodes[name]["fontcolor"] = default_font
        for name, attrs in nodes.items():
            dot.node(name, **attrs)
        for src, dst in edges:
            dot.edge(src, dst)
        path = filedialog.asksaveasfilename(defaultextension=extension,
                                            filetypes=[(format.upper() + " files", "*" + extension)])
        if path:
            dot.render(path, cleanup=True)

    def save_csv(self) -> None:
        """Export diagram definition as plain text (CSV-like, each line)."""
        text = self.text.get("1.0", tk.END)
        filename = filedialog.asksaveasfilename(defaultextension=".csv",
                                                filetypes=[("CSV files", "*.csv")])
        if not filename:
            return
        with open(filename, "w", encoding="utf-8") as f:
            for line in text.splitlines():
                f.write(line + "\n")

    def import_file(self) -> None:
        """Import diagram description from a text or csv file."""
        filename = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("CSV files", "*.csv"), ("All files", "*.*")])
        if not filename:
            return
        try:
            with open(filename, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile leggere il file: {e}")
            return
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)
        self.do_update()


def main() -> None:
    root = tk.Tk()
    app = DiagramApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()