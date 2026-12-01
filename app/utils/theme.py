import pathlib
import re
import streamlit as st

CONFIG = pathlib.Path(".streamlit/config.toml")


def current_mode():
    try:
        m = re.search(r'base\s*=\s*"(\w+)"', CONFIG.read_text())
        return m.group(1) if m else "dark"
    except Exception:
        return "dark"


def set_mode(mode):
    CONFIG.parent.mkdir(exist_ok=True)
    CONFIG.write_text(f'[theme]\nbase = "{mode}"\nprimaryColor = "#7C3AED"\n')


def theme_toggle():
    """Sidebar switch that saves the theme to .streamlit/config.toml."""
    mode = current_mode()
    dark = st.sidebar.toggle("🌙 Dark mode", value=(mode == "dark"))
    new = "dark" if dark else "light"
    if new != mode:
        set_mode(new)
        st.rerun()