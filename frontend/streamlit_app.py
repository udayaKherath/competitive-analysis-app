import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import os
from pathlib import Path
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Competitive Analysis System",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 2rem;
    }
    .stTabs [data-baseweb="tab"] {
        font-size: 1.1rem;
        font-weight: 500;
    }
    
    /* Sidebar button styling */
    section[data-testid="stSidebar"] button[kind="primary"] {
        background-color: #28a745 !important;
        border-color: #28a745 !important;
        color: white !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"]:hover {
        background-color: #218838 !important;
        border-color: #1e7e34 !important;
    }
    
    /* Filter section highlight */
    .filter-header {
        background: linear-gradient(90deg, #1f77b4 0%, #4a9fd8 100%);
        color: white;
        padding: 0.8rem;
        border-radius: 0.5rem;
        margin-bottom: 1rem;
        font-weight: bold;
        font-size: 1.2rem;
    }
            
    .feature-title {
        font-size: 1.3rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    .feature-list {
        font-size: 1.1rem;
        line-height: 1.8;
    }
    </style>
""", unsafe_allow_html=True)

# Load data function
@st.cache_data
def load_data_from_file(file_path):
    """Load data from JSON file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data, None
    except FileNotFoundError:
        return None, f"File not found: {file_path}"
    except json.JSONDecodeError as e:
        return None, f"Invalid JSON format: {str(e)}"
    except Exception as e:
        return None, f"Error loading file: {str(e)}"

# Process data for analysis
def process_data(data):
    products_list = []
    for retailer_data in data['retailers']:
        retailer_name = retailer_data['retailer'].capitalize()
        for product in retailer_data['products']:
            # Get product type
            product_type = product.get('product_type', 'Other')
            brand = product.get('brand', 'Other')
            capacity = product.get('capacity', 'Other')
            inverter_type = product.get('inverter_type', 'Other')
            
            # Initialize regular_price with default value
            regular_price = 0.0
            
            # Determine current price based on available fields
            if 'current_price' in product:
                current_price = product['current_price']
            elif 'selling_price' in product:
                current_price = product['selling_price']
            elif 'with_installation' in product:
                current_price = product['with_installation']
            else:
                current_price = product['price'][0] if isinstance(product['price'], list) else product['price']
            
            # Extract regular_price if available (for products on sale)
            if 'regular_price' in product:
                original_price = product['regular_price']
            
            # Determine original price
            if 'original_price' in product:
                original_price = product['original_price']
            elif 'market_price' in product:
                original_price = product['market_price']
            elif 'without_installation' in product:
                regular_price = product['without_installation']
            else:
                original_price = product['price'][1] if isinstance(product['price'], list) and len(product['price']) > 1 else current_price
            
            discount = ((original_price - current_price) / original_price * 100) if original_price > current_price else 0
            
            products_list.append({
                'Product Type': product_type,
                'Brand': brand,
                'Capacity': capacity,
                'Inverter Type': inverter_type,
                'Retailer': retailer_name,
                'Product': product['title'],
                'Current Price': current_price,
                'Regular Price': regular_price,
                'Original Price': original_price,
                'Discount %': round(discount, 1),
                'Availability': product['availability'],
                'URL': product['url'],
                'Warranty': '; '.join(product['warranty'][:2]) if len(product['warranty']) > 2 else '; '.join(product['warranty'])
            })
    
    return pd.DataFrame(products_list)


def run_scraping_analysis(main_script_path=None):
    """Trigger the main scraping script"""
    try:
        import subprocess
        import sys
        
        if main_script_path is None:
            possible_paths = [
                './main.py',
                '../main.py',
                '../../main.py',
                os.path.join(os.path.dirname(__file__), '..', 'main.py'),
                os.path.join(os.path.dirname(__file__), 'main.py')
            ]
            
            for path in possible_paths:
                if os.path.exists(path):
                    main_script_path = path
                    break
            
            if main_script_path is None:
                return False, "Could not find main.py. Please specify the path."
        
        if not os.path.exists(main_script_path):
            return False, f"Script not found: {main_script_path}"
        
        script_dir = os.path.dirname(os.path.abspath(main_script_path))
        if not script_dir:
            script_dir = '.'
        
        project_root = os.path.dirname(script_dir)
        
        env = os.environ.copy()
        python_path = env.get('PYTHONPATH', '')
        
        paths_to_add = [script_dir, project_root]
        if python_path:
            env['PYTHONPATH'] = os.pathsep.join(paths_to_add + [python_path])
        else:
            env['PYTHONPATH'] = os.pathsep.join(paths_to_add)
        
        env['PYTHONIOENCODING'] = 'utf-8'
        
        result = subprocess.run(
            [sys.executable, '-u', main_script_path],
            capture_output=True, 
            text=True,
            timeout=300,
            cwd=script_dir,
            env=env,
            encoding='utf-8',
            errors='replace'
        )
        
        if result.returncode == 0:
            return True, "Analysis completed successfully!"
        else:
            error_msg = result.stderr if result.stderr else result.stdout
            return False, f"Error: {error_msg[:500]}"
            
    except subprocess.TimeoutExpired:
        return False, "Analysis timed out after 5 minutes"
    except Exception as e:
        return False, f"Error running analysis: {str(e)}"


def get_strategic_analysis(llm, browns_data: dict, competitor_data: dict):

    prompt = f"""You are a pricing strategy consultant for Browns, a retailer competing with Singer and Abans.
Analyze this competitve data:
Browns: {json.dumps(browns_data, indent=2)}
Competitors: {json.dumps(competitor_data, indent=2)}

Provide:
1. Pricing position analysis (are we competitive?)
2. Specific price adjustment recommendations (which products to adjust and by how much)
3. Pricing strategy suggestions (premium positioning, value pricing, match competition)
4. Risk assessment of current pricing

Be specific with numbers and actionable recommendations."""
    

    try:
        response = llm.invoke(prompt)
        return response
    except Exception as e:
        return f"Error generating analysis: {str(e)}"
    
def get_llm():
    return ChatGroq(
        groq_api_key=os.getenv("GROQ_API_KEY"),
        model="llama-3.3-70b-versatile"
    )

# Main app
def main():
    # Initialize session state
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
    if 'current_data' not in st.session_state:
        st.session_state.current_data = None
    if 'analysis_running' not in st.session_state:
        st.session_state.analysis_running = False
    if 'selected_product_type' not in st.session_state:
        st.session_state.selected_product_type = 'All Products'
    
    # Sidebar
    with st.sidebar:
        st.markdown("<h2 style='color: #1f77b4;'>🎯 Competitive Analysis</h2>", unsafe_allow_html=True)
        st.markdown("---")
        
        # === DATA SOURCE SECTION ===
        st.markdown("### 📂 Data Management")
        
        # Run New Analysis
        with st.expander("🔄 Run New Analysis", expanded=False):
            st.info("Execute scraping script to fetch fresh data")
            main_script_path = st.text_input("Script path:", value="main.py", key="script_path")
            
            if st.button("🚀 Start Analysis", use_container_width=True, type="primary", key="run_btn"):
                st.session_state.analysis_running = True
                st.session_state.main_script_path = main_script_path
                st.rerun()
        
        # Load from File
        with st.expander("📁 Load from File", expanded=True):
            default_path = "retailer_products.json"
            file_path = st.text_input("File path:", value=default_path, key="file_path")
            
            if st.button("📥 Load Data", use_container_width=True, type="primary", key="load_btn"):
                data, error_msg = load_data_from_file(file_path)
                if data:
                    st.session_state.current_data = data
                    st.session_state.data_loaded = True
                    st.success(f"✅ Loaded {len(data.get('retailers', []))} retailers!")
                    st.rerun()
                else:
                    st.error(error_msg)
        
        # Upload JSON
        with st.expander("📤 Upload JSON", expanded=False):
            uploaded_file = st.file_uploader("Choose a JSON file", type=['json'], key="upload")
            if uploaded_file is not None:
                try:
                    data = json.load(uploaded_file)
                    st.session_state.current_data = data
                    st.session_state.data_loaded = True
                    st.success("✅ File uploaded successfully!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error reading file: {str(e)}")
        
        # Run analysis if triggered
        if st.session_state.analysis_running:
            with st.spinner("Running analysis... This may take a few minutes."):
                script_path = st.session_state.get('main_script_path', 'main.py')
                success, message = run_scraping_analysis(script_path)
                
                if success:
                    st.success(message)
                    st.session_state.analysis_running = False
                    st.session_state.data_loaded = False
                    st.rerun()
                else:
                    st.error(message)
                    st.session_state.analysis_running = False
        
        # Get current data
        data = st.session_state.current_data
        
        # Show data status
        if st.session_state.data_loaded and data:
            st.markdown("---")
            st.success("✅ Data Loaded Successfully")
            
            total_retailers = len(data.get('retailers', []))
            total_products = sum(len(r.get('products', [])) for r in data.get('retailers', []))
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Retailers", total_retailers)
            with col2:
                st.metric("Products", total_products)
        
        # === FILTERS SECTION - ALWAYS VISIBLE WHEN DATA LOADED ===
        if st.session_state.data_loaded and data:
            st.markdown("---")
            st.markdown("<div class='filter-header'>🔍 FILTERS</div>", unsafe_allow_html=True)
            
            df = process_data(data)
            
            # 1. PRODUCT TYPE FILTER
            st.markdown("#### 📦 Product Type")
            product_types = sorted(df['Product Type'].unique())
            selected_product_type = st.selectbox(
                "Filter by product category:",
                options=['All Products'] + product_types,
                index=0,
                key='product_type_filter'
            )
            st.session_state.selected_product_type = selected_product_type
            
            # Show product count for selected type
            if selected_product_type != 'All Products':
                type_count = len(df[df['Product Type'] == selected_product_type])
                st.caption(f"📊 {type_count} products in this category")
            else:
                st.caption(f"📊 {len(df)} total products")
            
            # Filter dataframe by product type
            if selected_product_type != 'All Products':
                df = df[df['Product Type'] == selected_product_type]
            
            st.markdown("---")
            
            # 2. RETAILER FILTER
            st.markdown("#### 🏪 Retailers")
            available_retailers = df['Retailer'].unique()
            selected_retailers = st.multiselect(
                "Select retailers to compare:",
                options=available_retailers,
                default=list(available_retailers),
                key='retailer_filter'
            )
            
            st.markdown("---")
            
            # 3. PRICE RANGE FILTER
            st.markdown("#### 💰 Price Range")
            if len(df) > 0:
                min_price = int(df['Current Price'].min())
                max_price = int(df['Current Price'].max())
                
                # Check if min and max are different
                if min_price < max_price:
                    price_range = st.slider(
                        "Filter by price:",
                        min_value=min_price,
                        max_value=max_price,
                        value=(min_price, max_price),
                        format="Rs. %d",
                        key='price_filter'
                    )
                    st.caption(f"Range: Rs. {price_range[0]:,} - Rs. {price_range[1]:,}")
                else:
                    # All products have the same price
                    price_range = (min_price, max_price)
                    st.info(f"All products are priced at Rs. {min_price:,}")
            else:
                price_range = (0, 0)
            
            st.markdown("---")
            
            # Clear all filters button
            if st.button("🔄 Reset All Filters", use_container_width=True):
                st.session_state.selected_product_type = 'All Products'
                st.rerun()
            
        else:
            selected_product_type = 'All Products'
            selected_retailers = []
            price_range = (0, 0)
            df = pd.DataFrame()
    
    # Main content area
    if not st.session_state.data_loaded or data is None:
        # Landing page when no data is loaded
        st.markdown("<h1 class='main-header'>📈 AI-Powered Competitive Analysis System</h1>", unsafe_allow_html=True)
        st.markdown("---")
        
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("""
            <div style='text-align: center; padding: 3rem;'>
                <h2>Welcome to the Competitive Analysis System</h2>
                <p style='font-size: 1.2rem; color: #666; margin-top: 1rem;'>
                    Load data from the sidebar to get started
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("### 🚀 Getting Started")
            st.markdown("""
            **Choose one of the options in the sidebar:**
            
            1. **📁 Load from File** - Import existing JSON data file
            2. **📤 Upload JSON** - Upload a file directly from your computer
            3. **🔄 Run New Analysis** - Execute the scraping script for fresh data
            """)
            
            st.markdown("---")
            st.markdown("### 📊 Features")
            
            feat_col1, feat_col2, feat_col3 = st.columns(3)
            with feat_col1:
                st.markdown("<div class='feature-title'>📈 Dashboard</div>", unsafe_allow_html=True)
                st.markdown("<div class='feature-list'>• Key metrics overview<br>• Price comparisons<br>• Discount analysis<br>• Visual charts</div>", unsafe_allow_html=True)
            with feat_col2:
                st.markdown("<div class='feature-title'>🔍 Smart Filters</div>", unsafe_allow_html=True)
                st.markdown("<div class='feature-list'>• <b>Product type filter</b><br>• Retailer selection<br>• Price range slider<br>• Real-time filtering</div>", unsafe_allow_html=True)
            with feat_col3:
                st.markdown("<div class='feature-title'>🛍️ Products</div>", unsafe_allow_html=True)
                st.markdown("<div class='feature-list'>• Detailed product info<br>• Warranty details<br>• Direct links<br>• Availability status</div>", unsafe_allow_html=True)
        
        return
    
    # Filter data
    if len(df) > 0:
        filtered_df = df[
            (df['Retailer'].isin(selected_retailers)) &
            (df['Current Price'] >= price_range[0]) &
            (df['Current Price'] <= price_range[1])
        ]
    else:
        filtered_df = df
    
    # Header with active filters display
    st.markdown("<h1 class='main-header'>📈 AI-Powered Competitive Analysis System</h1>", unsafe_allow_html=True)
    
    # Show active filters prominently
    filter_info = []
    if selected_product_type != 'All Products':
        filter_info.append(f"**Product Type:** {selected_product_type}")
    if len(selected_retailers) < len(df['Retailer'].unique()):
        filter_info.append(f"**Retailers:** {', '.join(selected_retailers)}")
    
    if filter_info:
        st.markdown(f"""
        <div style='background-color: #e3f2fd; padding: 1rem; border-radius: 0.5rem; border-left: 4px solid #1f77b4; margin-bottom: 1rem;'>
            <h4 style='margin: 0; color: #1565c0;'>🎯 Active Filters</h4>
            <p style='margin: 0.5rem 0 0 0; color: #555;'>{' | '.join(filter_info)}</p>
            <p style='margin: 0.3rem 0 0 0; color: #777; font-size: 0.9rem;'>Showing {len(filtered_df)} of {len(df)} products</p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown(f"*Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
    st.markdown("---")
    
    # Tabs
    tab1, tab2, tab3 = st.tabs(["📈 Dashboard", "🛍️ Products", "🧑‍💼 AI Analysis"])
    
    # ===== DASHBOARD TAB =====
    with tab1:
        if len(filtered_df) == 0:
            st.warning("⚠️ No products match the current filters. Please adjust your filter settings in the sidebar.")
            return
        
        st.markdown("### Key Metrics Overview")
        
        # Metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Total Products",
                value=len(filtered_df),
                delta=f"{len(selected_retailers)} retailers"
            )
        
        with col2:
            avg_price = filtered_df['Current Price'].mean()
            st.metric(
                label="Average Price",
                value=f"Rs. {avg_price:,.0f}",
                delta=f"{filtered_df['Discount %'].mean():.1f}% avg discount"
            )
        
        with col3:
            min_price = filtered_df['Current Price'].min()
            st.metric(
                label="Lowest Price",
                value=f"Rs. {min_price:,.0f}",
                delta=filtered_df[filtered_df['Current Price'] == min_price]['Retailer'].values[0]
            )
        
        with col4:
            max_discount = filtered_df['Discount %'].max()
            st.metric(
                label="Best Discount",
                value=f"{max_discount:.1f}%",
                delta=filtered_df[filtered_df['Discount %'] == max_discount]['Retailer'].values[0]
            )
        
        st.markdown("---")
        
        # Charts row
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### Price Comparison by Retailer")
            retailer_avg = filtered_df.groupby('Retailer')['Current Price'].mean().reset_index()
            fig_price = px.bar(
                retailer_avg,
                x='Retailer',
                y='Current Price',
                color='Retailer',
                text='Current Price',
                color_discrete_sequence=px.colors.qualitative.Set2
            )
            fig_price.update_traces(texttemplate='Rs. %{text:,.0f}', textposition='outside')
            fig_price.update_layout(
                showlegend=False,
                height=400,
                xaxis_title="",
                yaxis_title="Average Price (Rs.)"
            )
            st.plotly_chart(fig_price, use_container_width=True)
        
        with col2:
            st.markdown("#### Discount Percentage by Retailer")
            retailer_discount = filtered_df.groupby('Retailer')['Discount %'].mean().reset_index()
            fig_discount = px.bar(
                retailer_discount,
                x='Retailer',
                y='Discount %',
                color='Retailer',
                text='Discount %',
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            fig_discount.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
            fig_discount.update_layout(
                showlegend=False,
                height=400,
                xaxis_title="",
                yaxis_title="Average Discount (%)"
            )
            st.plotly_chart(fig_discount, use_container_width=True)
        
        st.markdown("---")
        
        # Price vs Discount scatter
        st.markdown("#### Price vs Discount Analysis")
        fig_scatter = px.scatter(
            filtered_df,
            x='Current Price',
            y='Discount %',
            color='Retailer',
            size='Original Price',
            hover_data=['Product', 'Product Type'],
            color_discrete_sequence=px.colors.qualitative.Bold
        )
        fig_scatter.update_layout(
            height=400,
            xaxis_title="Current Price (Rs.)",
            yaxis_title="Discount (%)"
        )
        st.plotly_chart(fig_scatter, use_container_width=True)
        
        st.markdown("---")

        # Comparison table
        st.markdown("#### Detailed Comparison Table")

        # Don't format prices yet - keep them as numbers for pivoting
        comparison_df = filtered_df[['Brand', 'Capacity', 'Inverter Type', 'Retailer', 'Product', 'Current Price', 'Original Price', 'Regular Price', 'Discount %', 'Availability']].copy()

        # Pivot the data to show retailers as columns
        pivot_df = comparison_df.pivot_table(
            index=['Brand', 'Capacity', 'Inverter Type', 'Product'],
            columns='Retailer',
            values='Current Price',
            aggfunc='first'
        )

        # Reset index to make the index columns regular columns
        pivot_df = pivot_df.reset_index()

        # NOW format the price columns (all columns except the first 4)
        retailer_columns = [col for col in pivot_df.columns if col not in ['Brand', 'Capacity', 'Inverter Type', 'Product']]
        for col in retailer_columns:
            pivot_df[col] = pivot_df[col].apply(lambda x: f"Rs. {x:,.0f}" if pd.notna(x) else '-')

        # Reorder columns
        column_order = ['Brand', 'Capacity', 'Inverter Type', 'Product'] + sorted(retailer_columns)
        pivot_df = pivot_df[column_order]

        st.dataframe(
            pivot_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Product": st.column_config.TextColumn("Product", width="large"),
                "Capacity": st.column_config.TextColumn("Capacity(BTU)", width="small"),
                "Inverter Type": st.column_config.TextColumn("Type", width="small"),
                **{col: st.column_config.TextColumn(col, width="medium") for col in retailer_columns}
            }
        )
    
    # ===== PRODUCTS TAB =====
    with tab2:
        st.markdown("### Product Details")
        
        if len(filtered_df) == 0:
            st.warning("⚠️ No products match the current filters.")
            return
        
        # Show current selection
        if selected_product_type != 'All Products':
            st.info(f"🎯 Showing **{selected_product_type}** products")
        
        # Retailer selector
        selected_retailer_view = st.selectbox(
            "Select a retailer to view details",
            options=['All Retailers'] + list(filtered_df['Retailer'].unique())
        )
        
        if selected_retailer_view == 'All Retailers':
            display_df = filtered_df
        else:
            display_df = filtered_df[filtered_df['Retailer'] == selected_retailer_view]
        
        st.markdown(f"*Showing {len(display_df)} products*")
        st.markdown("---")
        
        # Display products as cards
        for idx, row in display_df.iterrows():
            with st.expander(f"**{row['Retailer']}** - {row['Product']}", expanded=False):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.markdown(f"**Product Type:** {row['Product Type']}")
                    st.markdown(f"**Product Name:** {row['Product']}")
                    st.markdown(f"**Retailer:** {row['Retailer']}")
                    st.markdown(f"**Availability:** {row['Availability'].upper()}")
                    st.markdown(f"**URL:** [{row['URL'][:50]}...]({row['URL']})")
                
                with col2:
                    if row['Retailer'].lower() == "browns":
                        # Special display for Browns
                        st.markdown(f"✅ **With Installation:** Rs. {row['Current Price']:,.0f}")
                        st.markdown(f"✔️ **Without Installation:** Rs. {row['Regular Price']:,.0f}")
                        st.markdown(f"💲 **Regular Price:** Rs. {row['Original Price']:,.0f}")
                    else:
                        # Default display with strikethrough
                        st.markdown(f"### Rs. {row['Current Price']:,.0f}")
                        st.markdown(f"~~Rs. {row['Original Price']:,.0f}~~")
                        st.markdown(f"**Save {row['Discount %']}%**")
                
                st.markdown("---")
                st.markdown("**Warranty Information:**")
                st.info(row['Warranty'])

    # ===== AI ANALYSIS TAB =====
    with tab3:
        st.markdown("### AI-Powered Strategic Analysis")

        if selected_product_type != 'All products':
            st.info(f"🎯 Analysis for **{selected_product_type}** products")

        if len(filtered_df) > 0:
            st.markdown("#### Quick Insights")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Price Leader:**")
                cheapest = filtered_df.loc[filtered_df['Current Price'].idxmin()]
                st.success(f"{cheapest['Retailer']} - Rs. {cheapest['Current Price']:,.0f}")

                st.markdown("**Best Value:**")
                best_discount = filtered_df.loc[filtered_df['Discount %'].idxmax()]
                st.success(f"{best_discount['Retailer']} - {best_discount['Discount %']:.1f}% off")

            with col2:
                st.markdown("**Price Range:**")
                st.info(f"Rs. {filtered_df['Current Price'].min():,.0f} - Rs. {filtered_df['Current Price'].max():,.0f}")

                st.markdown("**Average Discount:**")
                st.info(f"{filtered_df['Discount %'].mean():.1f}%")

        st.markdown("---")

        # AI Analysis Button
        st.markdown("#### 🧑‍💼 Get Strategic Recommendations")

        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.button("🚀 Generate AI Analysis", use_container_width=True, type="primary"):
                st.session_state.show_ai_analysis = True

        # Display AI Analysis if button was clicked
        if st.session_state.get('show_ai_analysis', False):
            with st.spinner("🔄 Analyzing competitive data... This may take a moment."):
                try:
                    # Prepare data
                    browns_df = df[df['Retailer'] == 'Browns']
                    singer_df = df[df['Retailer'] == 'Singer']
                    abans_df = df[df['Retailer'] == 'Abans']

                    browns_data = browns_df.to_dict(orient='records')
                    competitor_data = {
                        "singer": singer_df.to_dict(orient='records'),
                        "abans": abans_df.to_dict(orient='records')
                    }

                    # Get LLM analysis
                    llm = get_llm()
                    response = get_strategic_analysis(llm, browns_data, competitor_data)

                    # Extract content from response
                    if hasattr(response, 'content'):
                        analysis_text = response.content
                    else:
                        analysis_text = str(response)

                    # Display analysis in a nice format
                    st.markdown("---")
                    st.markdown("### 📊 Strategic Analysis Report")

                    # Parse and format the analysis
                    sections = analysis_text.split('###')

                    for section in sections[1:]:  # Skip first empty section
                        lines = section.strip().split('\n')
                        if not lines:
                            continue

                        # Section title
                        title = lines[0].strip()

                        # Determine section icon
                        if '1.' in title or 'Pricing Position' in title:
                            icon = "💰"
                            color = "#1f77b4"
                        elif '2.' in title or 'Price Adjustment' in title:
                            icon = "🎯"
                            color = "#ff7f0e"
                        elif '3.' in title or 'Pricing Strategy' in title:
                            icon = "📈"
                            color = "#2ca02c"
                        elif '4.' in title or 'Risk Assessment' in title:
                            icon = "⚠️"
                            color = "#d62728"
                        else:
                            icon = "📌"
                            color = "#9467bd"

                        # Create expandable section
                        with st.expander(f"{icon} {title}", expanded=True):
                            # Section content
                            content = '\n'.join(lines[1:]).strip()
                            
                            # Format bullet points and sub-sections
                            formatted_content = content.replace('- **', '\n\n**')
                            formatted_content = formatted_content.replace('**Conclusion**:', '\n\n> **Conclusion:**')
                            
                            # Display in a styled container
                            st.markdown(f"""
                            <div style='background-color: #f8f9fa; padding: 1.5rem; border-radius: 0.5rem; border-left: 4px solid {color}; color: #212529;'>
                                {formatted_content}
                            </div>
                            """, unsafe_allow_html=True)
                            
                            # Additional formatting for readability
                            st.markdown("")
                    
                    st.markdown("---")
                    
                    # Action Items Summary
                    st.markdown("### ✅ Key Action Items")
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("""
                        <div style='background-color: #e3f2fd; padding: 1rem; border-radius: 0.5rem; border-left: 4px solid #1976d2;'>
                            <h4 style='color: #1565c0; margin-top: 0;'>🎯 Immediate Actions</h4>
                            <ul style='color: #212529;'>
                                <li>Review inverter model pricing</li>
                                <li>Analyze competitor positioning</li>
                                <li>Evaluate product mix</li>
                            </ul>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    with col2:
                        st.markdown("""
                        <div style='background-color: #f3e5f5; padding: 1rem; border-radius: 0.5rem; border-left: 4px solid #7b1fa2;'>
                            <h4 style='color: #6a1b9a; margin-top: 0;'>📈 Strategic Focus</h4>
                            <ul style='color: #212529;'>
                                <li>Monitor market trends</li>
                                <li>Track competitor pricing</li>
                                <li>Adjust strategy quarterly</li>
                            </ul>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    st.markdown("---")
                    
                    # Download option
                    col1, col2, col3 = st.columns([1, 2, 1])
                    with col2:
                        st.download_button(
                            label="📥 Download Analysis Report",
                            data=analysis_text,
                            file_name=f"competitive_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                            mime="text/plain",
                            use_container_width=True
                        )
                    
                except Exception as e:
                    st.error(f"❌ Error generating analysis: {str(e)}")
                    st.info("💡 Please check your GROQ API key and internet connection.")
        else:
            st.info("💡 Click the button above to generate a comprehensive strategic analysis based on competitive pricing data.")


if __name__ == "__main__":
    main()