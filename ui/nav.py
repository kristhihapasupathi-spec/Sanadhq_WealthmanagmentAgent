"""Page registry, so any page can link to any other without a circular import."""

from __future__ import annotations

import streamlit as st

PAGES: dict = {}


def go(key: str) -> None:
    page = PAGES.get(key)
    if page is not None:
        st.switch_page(page)
