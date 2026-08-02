import streamlit as st
import pandas as pd
import pydeck as pdk
from pyproj import Transformer


st.set_page_config(page_title="Ottawa Tree Canopy Explorer", layout="wide")

st.title("🌳 Ottawa Urban Tree Canopy")
st.caption("Interactive map exploring Ottawa's 300,000+ public urban trees using Open Data.")

# Load dataset directly from Open Ottawa URL
@st.cache_data
def load_data():

    url = "https://open.ottawa.ca/datasets/ottawa::tree-inventory.csv"
    
    try:
        df = pd.read_csv(url, low_memory=False)
    except Exception:

        url_alt = "https://maps.ottawa.ca/arcgis/rest/services/Forestry/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=json"
        df = pd.read_json(url_alt)
        
    df.columns = [c.upper() for c in df.columns]
    
    # Check coordinate format
    if 'LATITUDE' in df.columns and 'LONGITUDE' in df.columns and df['LATITUDE'].notna().any():
        df['LAT'] = pd.to_numeric(df['LATITUDE'], errors='coerce')
        df['LON'] = pd.to_numeric(df['LONGITUDE'], errors='coerce')
    else:
        x_col = 'X_COORD' if 'X_COORD' in df.columns else 'X'
        y_col = 'Y_COORD' if 'Y_COORD' in df.columns else 'Y'
        
        transformer = Transformer.from_crs("EPSG:32189", "EPSG:4326", always_xy=True)
        valid_coords = df.dropna(subset=[x_col, y_col])
        lons, lats = transformer.transform(valid_coords[x_col].values, valid_coords[y_col].values)
        
        df.loc[valid_coords.index, 'LON'] = lons
        df.loc[valid_coords.index, 'LAT'] = lats

    df = df.dropna(subset=['LON', 'LAT'])
    df['SPECIES'] = df['SPECIES'].fillna('Unknown Species')
    
    if 'DBH' in df.columns:
        df['DBH'] = pd.to_numeric(df['DBH'], errors='coerce').fillna(10)
    else:
        df['DBH'] = 10
        
    return df

with st.spinner("Downloading and processing Ottawa tree dataset..."):
    df = load_data()

# --- SIDEBAR CONTROLS ---
st.sidebar.header("Filter Options")

#Ward Filter
all_wards = ["All Wards"] + sorted([str(w) for w in df['WARD'].dropna().unique()])
selected_ward = st.sidebar.selectbox("Select Ward", all_wards)

if selected_ward != "All Wards":
    filtered_df = df[df['WARD'].astype(str) == selected_ward]
else:
    filtered_df = df

#Species Filter
species_list = ["All Species"] + sorted(list(filtered_df['SPECIES'].unique()))
selected_species = st.sidebar.selectbox("Select Tree Species", species_list)

if selected_species != "All Species":
    filtered_df = filtered_df[filtered_df['SPECIES'] == selected_species]

#Performance slider
max_trees = st.sidebar.slider("Max Trees to Display on Map", 1000, 50000, 15000, step=1000)
map_data = filtered_df.head(max_trees)

# --- DISPLAY METRICS ---
col1, col2, col3 = st.columns(3)
col1.metric("Matching Trees", f"{len(filtered_df):,}")
col2.metric("Displayed on Map", f"{len(map_data):,}")
col3.metric("Unique Species Found", f"{filtered_df['SPECIES'].nunique():,}")

# --- MAP RENDERING ---
st.subheader("Interactive Map")

if len(map_data) > 0:
    center_lat = map_data['LAT'].mean()
    center_lon = map_data['LON'].mean()

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_data,
        get_position=["LON", "LAT"],
        get_color="[46, 204, 113, 180]",  
        get_radius="DBH * 0.2 + 2",       
        pickable=True,
    )

    view_state = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lon,
        zoom=12,
        pitch=0,
    )

    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={"text": "Species: {SPECIES}\nTrunk Diameter: {DBH} cm\nWard: {WARD}"}
        )
    )
else:
    st.warning("No trees matching current filters.")
