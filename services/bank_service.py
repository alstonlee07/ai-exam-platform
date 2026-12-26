import pandas as pd
import streamlit as st

from utils import bank_store
from utils.data_loader import load_banks


@st.cache_data(ttl=300, show_spinner="載入題庫中…")
def load(paths: tuple[str, ...]) -> pd.DataFrame:
    contents = [bank_store.read_bank(path) for path in paths]
    return load_banks([c for c in contents if c])
