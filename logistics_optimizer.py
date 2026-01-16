"""
Logistics Optimization System for Thailand Delivery Network
============================================================
Mục tiêu: Phân tích và tối ưu hóa 36 điểm giao hàng ở Chachoengsao, Thái Lan
Sử dụng: DBSCAN, Convex Hull, TSP Analysis, Marginal Cost Analysis

Author: Logistics Optimization Tool
"""

import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler
from scipy.spatial import ConvexHull
from scipy.spatial.distance import cdist
import json
import warnings
warnings.filterwarnings('ignore')

# Mapbox API Key
MAPBOX_API_KEY = "pk.eyJ1Ijoia2FpZHJvZ2VyIiwiYSI6ImNtY3N3eDNpaDE4a2sydm9zbm5iNzg5ajQifQ.Pb8u43XvIHre0QHGEMIbRQ"

def load_data(file_path):
    """Load dữ liệu từ Excel file"""
    df = pd.read_excel(file_path)
    print(f"✅ Đã load {len(df)} điểm giao hàng")
    return df

def calculate_distance_matrix(df):
    """
    Tính ma trận khoảng cách Haversine giữa tất cả các cặp điểm
    Khoảng cách tính bằng km
    """
    coords = df[['to_latitude', 'to_longitude']].values
    
    # Haversine formula
    def haversine_matrix(coords):
        lat = np.radians(coords[:, 0])
        lon = np.radians(coords[:, 1])
        
        n = len(coords)
        dist_matrix = np.zeros((n, n))
        
        for i in range(n):
            for j in range(n):
                if i != j:
                    dlat = lat[j] - lat[i]
                    dlon = lon[j] - lon[i]
                    a = np.sin(dlat/2)**2 + np.cos(lat[i]) * np.cos(lat[j]) * np.sin(dlon/2)**2
                    c = 2 * np.arcsin(np.sqrt(a))
                    dist_matrix[i, j] = 6371 * c  # Earth radius in km
        
        return dist_matrix
    
    distance_matrix = haversine_matrix(coords)
    print(f"✅ Đã tính ma trận khoảng cách {len(df)}x{len(df)}")
    return distance_matrix

def run_dbscan_analysis(df, eps_km=5.0, min_samples=3):
    """
    Chạy thuật toán DBSCAN để phát hiện outliers
    
    Parameters:
    - eps_km: Bán kính tối đa để 2 điểm được coi là hàng xóm (km)
    - min_samples: Số điểm tối thiểu để tạo thành 1 cluster
    
    Returns:
    - df với cột 'cluster' và 'is_outlier'
    """
    coords = df[['to_latitude', 'to_longitude']].values
    
    # Chuyển đổi eps từ km sang radians (xấp xỉ)
    # 1 degree ~ 111 km
    eps_degrees = eps_km / 111.0
    
    # Chạy DBSCAN
    dbscan = DBSCAN(eps=eps_degrees, min_samples=min_samples, metric='haversine')
    coords_rad = np.radians(coords)
    clusters = dbscan.fit_predict(coords_rad)
    
    df_result = df.copy()
    df_result['cluster'] = clusters
    df_result['is_outlier'] = clusters == -1
    
    n_clusters = len(set(clusters)) - (1 if -1 in clusters else 0)
    n_outliers = (clusters == -1).sum()
    
    print(f"\n📊 KẾT QUẢ DBSCAN (eps={eps_km}km, min_samples={min_samples}):")
    print(f"   - Số cluster tìm được: {n_clusters}")
    print(f"   - Số điểm ngoại lai (outliers): {n_outliers}")
    print(f"   - Tỷ lệ ngoại lai: {n_outliers/len(df)*100:.1f}%")
    
    return df_result

def calculate_centroid(df):
    """Tính tâm địa lý (centroid) của tất cả các điểm"""
    centroid_lat = df['to_latitude'].mean()
    centroid_lon = df['to_longitude'].mean()
    return centroid_lat, centroid_lon

def calculate_distance_from_centroid(df):
    """Tính khoảng cách từ mỗi điểm đến tâm"""
    centroid_lat, centroid_lon = calculate_centroid(df)
    
    def haversine(lat1, lon1, lat2, lon2):
        R = 6371  # Earth radius in km
        lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
        c = 2 * np.arcsin(np.sqrt(a))
        return R * c
    
    df_result = df.copy()
    df_result['distance_from_centroid'] = df.apply(
        lambda row: haversine(centroid_lat, centroid_lon, row['to_latitude'], row['to_longitude']), 
        axis=1
    )
    return df_result, (centroid_lat, centroid_lon)

def calculate_marginal_cost(df, distance_matrix):
    """
    Tính Chi phí biên (Marginal Cost) cho từng điểm
    Dựa trên việc loại bỏ điểm đó sẽ giảm được bao nhiêu khoảng cách cho lộ trình TSP
    
    Sử dụng Nearest Neighbor heuristic cho TSP
    """
    n = len(df)
    
    def nearest_neighbor_tsp(dist_matrix, excluded_idx=None):
        """TSP bằng Nearest Neighbor heuristic"""
        n = len(dist_matrix)
        valid_indices = [i for i in range(n) if i != excluded_idx]
        
        if len(valid_indices) < 2:
            return 0
        
        # Bắt đầu từ điểm đầu tiên hợp lệ
        current = valid_indices[0]
        visited = {current}
        total_distance = 0
        
        while len(visited) < len(valid_indices):
            min_dist = float('inf')
            next_point = None
            
            for j in valid_indices:
                if j not in visited and dist_matrix[current][j] < min_dist:
                    min_dist = dist_matrix[current][j]
                    next_point = j
            
            if next_point is not None:
                total_distance += min_dist
                visited.add(next_point)
                current = next_point
        
        # Quay về điểm xuất phát
        total_distance += dist_matrix[current][valid_indices[0]]
        
        return total_distance
    
    # Tính tổng quãng đường với tất cả các điểm
    total_distance_all = nearest_neighbor_tsp(distance_matrix)
    
    marginal_costs = []
    for i in range(n):
        # Tính quãng đường khi loại bỏ điểm i
        distance_without_i = nearest_neighbor_tsp(distance_matrix, excluded_idx=i)
        # Chi phí biên = quãng đường bị tăng thêm do có điểm này
        marginal_cost = total_distance_all - distance_without_i
        marginal_costs.append(marginal_cost)
    
    df_result = df.copy()
    df_result['marginal_cost_km'] = marginal_costs
    
    avg_cost = np.mean(marginal_costs)
    std_cost = np.std(marginal_costs)
    
    # Đánh dấu các điểm có chi phí biên cao bất thường (> mean + 1.5*std)
    df_result['high_marginal_cost'] = df_result['marginal_cost_km'] > (avg_cost + 1.5 * std_cost)
    
    print(f"\n💰 PHÂN TÍCH CHI PHÍ BIÊN:")
    print(f"   - Tổng quãng đường TSP (36 điểm): {total_distance_all:.2f} km")
    print(f"   - Chi phí biên trung bình: {avg_cost:.2f} km")
    print(f"   - Độ lệch chuẩn: {std_cost:.2f} km")
    print(f"   - Số điểm có chi phí cao bất thường: {df_result['high_marginal_cost'].sum()}")
    
    return df_result, total_distance_all

def analyze_convex_hull(df):
    """
    Phân tích Convex Hull để xác định các điểm nằm ở biên
    """
    coords = df[['to_latitude', 'to_longitude']].values
    
    try:
        hull = ConvexHull(coords)
        hull_indices = hull.vertices
        
        df_result = df.copy()
        df_result['is_on_boundary'] = False
        df_result.loc[df_result.index[hull_indices], 'is_on_boundary'] = True
        
        print(f"\n🔺 PHÂN TÍCH CONVEX HULL:")
        print(f"   - Số điểm nằm trên biên: {len(hull_indices)}")
        print(f"   - Diện tích bao phủ: {hull.area * 111 * 111:.2f} km²")  # Xấp xỉ
        
        return df_result, hull
    except Exception as e:
        print(f"⚠️ Không thể tính Convex Hull: {e}")
        df_result = df.copy()
        df_result['is_on_boundary'] = False
        return df_result, None

def calculate_optimization_score(df):
    """
    Tính điểm tối ưu hóa tổng hợp cho mỗi địa điểm
    Điểm càng cao = càng nên cân nhắc loại bỏ
    """
    df_result = df.copy()
    
    # Normalize các metrics
    def normalize(series):
        if series.max() - series.min() == 0:
            return series * 0
        return (series - series.min()) / (series.max() - series.min())
    
    scores = np.zeros(len(df))
    
    # 1. Điểm từ DBSCAN (outlier = +40 điểm)
    if 'is_outlier' in df.columns:
        scores += df['is_outlier'].astype(int) * 40
    
    # 2. Điểm từ khoảng cách đến tâm (0-30 điểm)
    if 'distance_from_centroid' in df.columns:
        scores += normalize(df['distance_from_centroid']) * 30
    
    # 3. Điểm từ chi phí biên (0-20 điểm)
    if 'marginal_cost_km' in df.columns:
        scores += normalize(df['marginal_cost_km']) * 20
    
    # 4. Điểm từ việc nằm trên biên (-10 nếu có total_order cao)
    if 'is_on_boundary' in df.columns and 'total_order' in df.columns:
        # Điểm biên với ít đơn hàng = +10, nhiều đơn hàng = -5
        boundary_penalty = df.apply(
            lambda row: 10 if row['is_on_boundary'] and row['total_order'] < df['total_order'].median() else 0,
            axis=1
        )
        scores += boundary_penalty
    
    df_result['optimization_score'] = scores
    
    # Phân loại
    def categorize(score):
        if score >= 50:
            return 'Nên loại bỏ'
        elif score >= 30:
            return 'Cân nhắc'
        else:
            return 'Giữ lại'
    
    df_result['recommendation'] = df_result['optimization_score'].apply(categorize)
    
    print(f"\n🎯 KẾT QUẢ PHÂN LOẠI:")
    print(df_result['recommendation'].value_counts())
    
    return df_result

def generate_geojson(df, centroid):
    """Tạo GeoJSON cho visualization"""
    features = []
    
    # Thêm centroid
    features.append({
        "type": "Feature",
        "properties": {
            "type": "centroid",
            "name": "Tâm khu vực"
        },
        "geometry": {
            "type": "Point",
            "coordinates": [centroid[1], centroid[0]]
        }
    })
    
    # Thêm các điểm giao hàng
    for idx, row in df.iterrows():
        properties = {
            "type": "delivery_point",
            "customer_code": str(row['to_customer_code']),
            "total_order": int(row['total_order']),
            "address": str(row['to_customer_address'])[:100],
            "ward": str(row['to_ward_name']),
            "district": str(row['to_district_name']),
            "tpl": str(row['tpl_name']),
            "driver": str(row['driver_name']) if pd.notna(row['driver_name']) else "N/A"
        }
        
        # Thêm các metrics nếu có
        if 'cluster' in df.columns:
            properties['cluster'] = int(row['cluster'])
        if 'is_outlier' in df.columns:
            properties['is_outlier'] = bool(row['is_outlier'])
        if 'distance_from_centroid' in df.columns:
            properties['distance_from_centroid'] = round(row['distance_from_centroid'], 2)
        if 'marginal_cost_km' in df.columns:
            properties['marginal_cost_km'] = round(row['marginal_cost_km'], 2)
        if 'optimization_score' in df.columns:
            properties['optimization_score'] = round(row['optimization_score'], 2)
        if 'recommendation' in df.columns:
            properties['recommendation'] = row['recommendation']
        
        features.append({
            "type": "Feature",
            "properties": properties,
            "geometry": {
                "type": "Point",
                "coordinates": [row['to_longitude'], row['to_latitude']]
            }
        })
    
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }
    
    return geojson

def generate_html_dashboard(df, geojson, centroid, total_tsp_distance):
    """Tạo HTML dashboard với Mapbox"""
    
    # Chuẩn bị dữ liệu cho bảng
    table_data = df[['to_customer_code', 'total_order', 'to_ward_name', 'to_district_name', 
                     'distance_from_centroid', 'marginal_cost_km', 'optimization_score', 
                     'recommendation', 'is_outlier', 'cluster']].copy()
    table_data = table_data.sort_values('optimization_score', ascending=False)
    
    # Đếm số lượng theo recommendation
    recommendation_counts = df['recommendation'].value_counts().to_dict()
    
    html_content = f'''<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Logistics Optimization Dashboard - Chachoengsao, Thailand</title>
    <script src='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.js'></script>
    <link href='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.css' rel='stylesheet' />
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }}
        
        body {{
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            min-height: 100vh;
            color: #fff;
        }}
        
        .header {{
            background: linear-gradient(90deg, #0f3460 0%, #533483 100%);
            padding: 20px 40px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        }}
        
        .header h1 {{
            font-size: 1.8rem;
            background: linear-gradient(90deg, #00d9ff, #00ff88);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        
        .header .subtitle {{
            color: #aaa;
            font-size: 0.9rem;
        }}
        
        .main-container {{
            display: grid;
            grid-template-columns: 1fr 400px;
            gap: 20px;
            padding: 20px;
            height: calc(100vh - 100px);
        }}
        
        .map-section {{
            background: #1e1e30;
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 8px 32px rgba(0,0,0,0.3);
        }}
        
        #map {{
            width: 100%;
            height: 100%;
        }}
        
        .sidebar {{
            display: flex;
            flex-direction: column;
            gap: 15px;
            overflow-y: auto;
        }}
        
        .card {{
            background: linear-gradient(145deg, #1e1e30 0%, #252540 100%);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.2);
        }}
        
        .card h3 {{
            color: #00d9ff;
            margin-bottom: 15px;
            font-size: 1.1rem;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }}
        
        .stat-item {{
            background: rgba(255,255,255,0.05);
            padding: 15px;
            border-radius: 10px;
            text-align: center;
        }}
        
        .stat-value {{
            font-size: 1.8rem;
            font-weight: bold;
            color: #00ff88;
        }}
        
        .stat-label {{
            font-size: 0.75rem;
            color: #888;
            margin-top: 5px;
        }}
        
        .recommendation-list {{
            max-height: 300px;
            overflow-y: auto;
        }}
        
        .rec-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px;
            margin: 5px 0;
            background: rgba(255,255,255,0.05);
            border-radius: 8px;
            border-left: 4px solid;
        }}
        
        .rec-item.remove {{
            border-color: #ff4757;
        }}
        
        .rec-item.consider {{
            border-color: #ffa502;
        }}
        
        .rec-item.keep {{
            border-color: #2ed573;
        }}
        
        .rec-code {{
            font-weight: bold;
            color: #fff;
        }}
        
        .rec-score {{
            font-size: 0.85rem;
            padding: 3px 8px;
            border-radius: 12px;
            background: rgba(255,255,255,0.1);
        }}
        
        .legend {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 0.85rem;
        }}
        
        .legend-color {{
            width: 20px;
            height: 20px;
            border-radius: 50%;
        }}
        
        .controls {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        
        .control-group {{
            display: flex;
            flex-direction: column;
            gap: 5px;
        }}
        
        .control-group label {{
            font-size: 0.85rem;
            color: #aaa;
        }}
        
        .slider {{
            width: 100%;
            accent-color: #00d9ff;
        }}
        
        .btn {{
            padding: 12px 20px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-weight: bold;
            transition: all 0.3s ease;
        }}
        
        .btn-primary {{
            background: linear-gradient(90deg, #00d9ff, #00ff88);
            color: #1a1a2e;
        }}
        
        .btn-primary:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(0,217,255,0.4);
        }}
        
        .btn-secondary {{
            background: rgba(255,255,255,0.1);
            color: #fff;
        }}
        
        .btn-secondary:hover {{
            background: rgba(255,255,255,0.2);
        }}
        
        .mapboxgl-popup-content {{
            background: #1e1e30 !important;
            color: #fff !important;
            border-radius: 10px !important;
            padding: 15px !important;
            box-shadow: 0 4px 20px rgba(0,0,0,0.4) !important;
        }}
        
        .mapboxgl-popup-close-button {{
            color: #fff !important;
            font-size: 20px !important;
        }}
        
        .popup-title {{
            font-weight: bold;
            color: #00d9ff;
            margin-bottom: 10px;
            font-size: 1.1rem;
        }}
        
        .popup-info {{
            font-size: 0.85rem;
            line-height: 1.6;
        }}
        
        .popup-info strong {{
            color: #00ff88;
        }}
        
        .cluster-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.75rem;
            margin-top: 8px;
        }}
        
        .cluster-badge.outlier {{
            background: #ff4757;
        }}
        
        .cluster-badge.cluster {{
            background: #2ed573;
        }}
        
        @keyframes pulse {{
            0%, 100% {{ transform: scale(1); opacity: 1; }}
            50% {{ transform: scale(1.1); opacity: 0.8; }}
        }}
        
        .highlight {{
            animation: pulse 2s infinite;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>🚚 Logistics Optimization Dashboard</h1>
            <p class="subtitle">Chachoengsao Province, Thailand - 36 Delivery Points Analysis</p>
        </div>
        <div style="text-align: right;">
            <div style="color: #00ff88; font-size: 1.2rem;">Tổng quãng đường TSP</div>
            <div style="font-size: 2rem; font-weight: bold;">{total_tsp_distance:.1f} km</div>
        </div>
    </div>
    
    <div class="main-container">
        <div class="map-section">
            <div id="map"></div>
        </div>
        
        <div class="sidebar">
            <div class="card">
                <h3>📊 Thống kê tổng quan</h3>
                <div class="stats-grid">
                    <div class="stat-item">
                        <div class="stat-value">36</div>
                        <div class="stat-label">Tổng điểm giao</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" style="color: #ff4757;">{recommendation_counts.get('Nên loại bỏ', 0)}</div>
                        <div class="stat-label">Nên loại bỏ</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" style="color: #ffa502;">{recommendation_counts.get('Cân nhắc', 0)}</div>
                        <div class="stat-label">Cân nhắc</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" style="color: #2ed573;">{recommendation_counts.get('Giữ lại', 0)}</div>
                        <div class="stat-label">Giữ lại</div>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3>🎯 Điều khiển hiển thị</h3>
                <div class="controls">
                    <div class="control-group">
                        <label>Bán kính DBSCAN (km): <span id="epsValue">5</span></label>
                        <input type="range" class="slider" id="epsSlider" min="1" max="15" value="5">
                    </div>
                    <button class="btn btn-primary" onclick="toggleHeatmap()">🔥 Bật/Tắt Heatmap</button>
                    <button class="btn btn-secondary" onclick="toggleClusters()">🔵 Hiện/Ẩn Clusters</button>
                    <button class="btn btn-secondary" onclick="fitToBounds()">🗺️ Xem toàn bộ</button>
                </div>
            </div>
            
            <div class="card">
                <h3>🔍 Chú thích</h3>
                <div class="legend">
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ff4757;"></div>
                        <span>Outlier - Nên loại bỏ</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #ffa502;"></div>
                        <span>Cân nhắc loại bỏ</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #2ed573;"></div>
                        <span>Giữ lại</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background: #00d9ff;"></div>
                        <span>Tâm khu vực (Centroid)</span>
                    </div>
                </div>
            </div>
            
            <div class="card" style="flex: 1;">
                <h3>📋 Danh sách điểm cần xem xét</h3>
                <div class="recommendation-list">
                    {"".join([f'''
                    <div class="rec-item {'remove' if row['recommendation'] == 'Nên loại bỏ' else 'consider' if row['recommendation'] == 'Cân nhắc' else 'keep'}">
                        <div>
                            <div class="rec-code">{row['to_customer_code']}</div>
                            <div style="font-size: 0.75rem; color: #888;">{row['to_ward_name']}</div>
                        </div>
                        <div class="rec-score">Score: {row['optimization_score']:.0f}</div>
                    </div>
                    ''' for _, row in table_data.head(15).iterrows()])}
                </div>
            </div>
        </div>
    </div>
    
    <script>
        mapboxgl.accessToken = '{MAPBOX_API_KEY}';
        
        const geojsonData = {json.dumps(geojson)};
        const centroid = [{centroid[1]}, {centroid[0]}];
        
        const map = new mapboxgl.Map({{
            container: 'map',
            style: 'mapbox://styles/mapbox/dark-v11',
            center: centroid,
            zoom: 10
        }});
        
        map.addControl(new mapboxgl.NavigationControl());
        map.addControl(new mapboxgl.FullscreenControl());
        
        let heatmapVisible = false;
        let clustersVisible = true;
        
        map.on('load', () => {{
            // Add source
            map.addSource('delivery-points', {{
                type: 'geojson',
                data: geojsonData
            }});
            
            // Heatmap layer (hidden by default)
            map.addLayer({{
                id: 'heatmap-layer',
                type: 'heatmap',
                source: 'delivery-points',
                filter: ['==', ['get', 'type'], 'delivery_point'],
                layout: {{
                    'visibility': 'none'
                }},
                paint: {{
                    'heatmap-weight': ['interpolate', ['linear'], ['get', 'total_order'], 0, 0, 500, 1],
                    'heatmap-intensity': 1,
                    'heatmap-color': [
                        'interpolate', ['linear'], ['heatmap-density'],
                        0, 'rgba(0,0,255,0)',
                        0.2, 'rgb(0,255,255)',
                        0.4, 'rgb(0,255,0)',
                        0.6, 'rgb(255,255,0)',
                        0.8, 'rgb(255,128,0)',
                        1, 'rgb(255,0,0)'
                    ],
                    'heatmap-radius': 30,
                    'heatmap-opacity': 0.7
                }}
            }});
            
            // Outlier points (red)
            map.addLayer({{
                id: 'outlier-points',
                type: 'circle',
                source: 'delivery-points',
                filter: ['all', 
                    ['==', ['get', 'type'], 'delivery_point'],
                    ['==', ['get', 'recommendation'], 'Nên loại bỏ']
                ],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'total_order'], 0, 8, 500, 20],
                    'circle-color': '#ff4757',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Consider points (orange)
            map.addLayer({{
                id: 'consider-points',
                type: 'circle',
                source: 'delivery-points',
                filter: ['all', 
                    ['==', ['get', 'type'], 'delivery_point'],
                    ['==', ['get', 'recommendation'], 'Cân nhắc']
                ],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'total_order'], 0, 8, 500, 20],
                    'circle-color': '#ffa502',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Keep points (green)
            map.addLayer({{
                id: 'keep-points',
                type: 'circle',
                source: 'delivery-points',
                filter: ['all', 
                    ['==', ['get', 'type'], 'delivery_point'],
                    ['==', ['get', 'recommendation'], 'Giữ lại']
                ],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'total_order'], 0, 8, 500, 20],
                    'circle-color': '#2ed573',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Centroid marker
            map.addLayer({{
                id: 'centroid-point',
                type: 'circle',
                source: 'delivery-points',
                filter: ['==', ['get', 'type'], 'centroid'],
                paint: {{
                    'circle-radius': 15,
                    'circle-color': '#00d9ff',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 3,
                    'circle-opacity': 1
                }}
            }});
            
            // Labels for customer codes
            map.addLayer({{
                id: 'point-labels',
                type: 'symbol',
                source: 'delivery-points',
                filter: ['==', ['get', 'type'], 'delivery_point'],
                layout: {{
                    'text-field': ['get', 'customer_code'],
                    'text-size': 10,
                    'text-offset': [0, 1.5],
                    'text-anchor': 'top'
                }},
                paint: {{
                    'text-color': '#fff',
                    'text-halo-color': '#000',
                    'text-halo-width': 1
                }}
            }});
            
            // Click handlers
            const layers = ['outlier-points', 'consider-points', 'keep-points', 'centroid-point'];
            
            layers.forEach(layer => {{
                map.on('click', layer, (e) => {{
                    const props = e.features[0].properties;
                    const coords = e.features[0].geometry.coordinates.slice();
                    
                    let popupContent = '';
                    
                    if (props.type === 'centroid') {{
                        popupContent = `
                            <div class="popup-title">📍 Tâm khu vực (Centroid)</div>
                            <div class="popup-info">
                                Đây là điểm trung tâm của tất cả các điểm giao hàng
                            </div>
                        `;
                    }} else {{
                        popupContent = `
                            <div class="popup-title">📦 KH: ${{props.customer_code}}</div>
                            <div class="popup-info">
                                <strong>Đơn hàng:</strong> ${{props.total_order}}<br>
                                <strong>Phường/Xã:</strong> ${{props.ward}}<br>
                                <strong>Quận/Huyện:</strong> ${{props.district}}<br>
                                <strong>3PL:</strong> ${{props.tpl}}<br>
                                <strong>Tài xế:</strong> ${{props.driver}}<br>
                                <hr style="border-color: #333; margin: 8px 0;">
                                <strong>Khoảng cách đến tâm:</strong> ${{props.distance_from_centroid}} km<br>
                                <strong>Chi phí biên:</strong> ${{props.marginal_cost_km}} km<br>
                                <strong>Điểm tối ưu:</strong> ${{props.optimization_score}}<br>
                                <span class="cluster-badge ${{props.is_outlier === 'true' || props.is_outlier === true ? 'outlier' : 'cluster'}}">
                                    ${{props.is_outlier === 'true' || props.is_outlier === true ? '⚠️ OUTLIER' : '✅ Cluster ' + props.cluster}}
                                </span>
                            </div>
                        `;
                    }}
                    
                    new mapboxgl.Popup()
                        .setLngLat(coords)
                        .setHTML(popupContent)
                        .addTo(map);
                }});
                
                map.on('mouseenter', layer, () => {{
                    map.getCanvas().style.cursor = 'pointer';
                }});
                
                map.on('mouseleave', layer, () => {{
                    map.getCanvas().style.cursor = '';
                }});
            }});
        }});
        
        function toggleHeatmap() {{
            heatmapVisible = !heatmapVisible;
            map.setLayoutProperty('heatmap-layer', 'visibility', heatmapVisible ? 'visible' : 'none');
        }}
        
        function toggleClusters() {{
            clustersVisible = !clustersVisible;
            ['outlier-points', 'consider-points', 'keep-points'].forEach(layer => {{
                map.setLayoutProperty(layer, 'visibility', clustersVisible ? 'visible' : 'none');
            }});
        }}
        
        function fitToBounds() {{
            const bounds = new mapboxgl.LngLatBounds();
            geojsonData.features.forEach(feature => {{
                bounds.extend(feature.geometry.coordinates);
            }});
            map.fitBounds(bounds, {{ padding: 50 }});
        }}
        
        // EPS slider
        document.getElementById('epsSlider').addEventListener('input', function() {{
            document.getElementById('epsValue').textContent = this.value;
        }});
    </script>
</body>
</html>'''
    
    return html_content

def export_analysis_report(df, output_path):
    """Xuất báo cáo phân tích ra Excel"""
    # Sắp xếp theo điểm tối ưu
    df_export = df.sort_values('optimization_score', ascending=False)
    
    # Chọn các cột cần thiết
    columns_to_export = [
        'to_customer_code', 'total_order', 'to_customer_address', 
        'to_ward_name', 'to_district_name', 'tpl_name', 'driver_name',
        'to_latitude', 'to_longitude',
        'cluster', 'is_outlier', 'distance_from_centroid', 
        'marginal_cost_km', 'is_on_boundary', 'optimization_score', 'recommendation'
    ]
    
    available_columns = [col for col in columns_to_export if col in df_export.columns]
    df_export = df_export[available_columns]
    
    df_export.to_excel(output_path, index=False)
    print(f"\n✅ Đã xuất báo cáo: {output_path}")

def main():
    """Main function"""
    print("="*60)
    print("🚚 LOGISTICS OPTIMIZATION SYSTEM")
    print("   Chachoengsao Province, Thailand")
    print("="*60)
    
    # 1. Load data
    df = load_data("data_thai_land.xlsx")
    
    # 2. Calculate distance matrix
    distance_matrix = calculate_distance_matrix(df)
    
    # 3. Run DBSCAN
    df = run_dbscan_analysis(df, eps_km=5.0, min_samples=3)
    
    # 4. Calculate distance from centroid
    df, centroid = calculate_distance_from_centroid(df)
    
    # 5. Calculate marginal cost
    df, total_tsp_distance = calculate_marginal_cost(df, distance_matrix)
    
    # 6. Analyze Convex Hull
    df, hull = analyze_convex_hull(df)
    
    # 7. Calculate optimization score
    df = calculate_optimization_score(df)
    
    # 8. Generate GeoJSON
    geojson = generate_geojson(df, centroid)
    
    # Save GeoJSON
    with open("delivery_points.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)
    print(f"\n✅ Đã lưu GeoJSON: delivery_points.geojson")
    
    # 9. Generate HTML Dashboard
    html_content = generate_html_dashboard(df, geojson, centroid, total_tsp_distance)
    
    with open("logistics_dashboard.html", "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"✅ Đã tạo Dashboard: logistics_dashboard.html")
    
    # 10. Export analysis report
    export_analysis_report(df, "analysis_report.xlsx")
    
    # 11. Print summary
    print("\n" + "="*60)
    print("📊 TÓM TẮT KẾT QUẢ")
    print("="*60)
    
    outliers = df[df['recommendation'] == 'Nên loại bỏ']
    consider = df[df['recommendation'] == 'Cân nhắc']
    
    print(f"\n🔴 CÁC ĐIỂM NÊN LOẠI BỎ ({len(outliers)} điểm):")
    if len(outliers) > 0:
        for _, row in outliers.iterrows():
            print(f"   - KH {row['to_customer_code']}: {row['to_ward_name']} | "
                  f"Đơn hàng: {row['total_order']} | Score: {row['optimization_score']:.1f}")
    
    print(f"\n🟠 CÁC ĐIỂM CẦN CÂN NHẮC ({len(consider)} điểm):")
    if len(consider) > 0:
        for _, row in consider.iterrows():
            print(f"   - KH {row['to_customer_code']}: {row['to_ward_name']} | "
                  f"Đơn hàng: {row['total_order']} | Score: {row['optimization_score']:.1f}")
    
    print(f"\n💡 ĐỀ XUẤT:")
    print(f"   1. Loại bỏ {len(outliers)} điểm ngoại lai để giảm leadtime")
    print(f"   2. Xem xét {len(consider)} điểm có chi phí vận hành cao")
    print(f"   3. Mở file logistics_dashboard.html để xem bản đồ trực quan")
    
    return df

if __name__ == "__main__":
    result_df = main()
