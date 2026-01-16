import pandas as pd
import numpy as np
from math import radians, cos, sin, asin, sqrt

def haversine(lon1, lat1, lon2, lat2):
    """Tính khoảng cách Haversine"""
    if lat1 == 0 or lat2 == 0 or lon1 == 0 or lon2 == 0:
        return 0
    
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    km = 6371 * c
    return km

print("📖 Đang đọc file gốc...")
df = pd.read_excel(r'C:\Users\admin\Changeon\data_thai_land.xlsx')

print(f"✅ Tìm thấy {len(df)} khách hàng")
print(f"   Cột hiện có: {df.columns.tolist()}")

# Tính tổng khoảng cách cho mỗi khách hàng
print("\n🚗 Tính tổng khoảng cách cho mỗi khách hàng...")

distance_list = []

for i, row_i in df.iterrows():
    lat_i = row_i['to_latitude']
    lon_i = row_i['to_longitude']
    total_distance = 0
    count_valid = 0
    
    # Tính khoảng cách đến tất cả khách hàng khác
    for j, row_j in df.iterrows():
        if i != j:
            lat_j = row_j['to_latitude']
            lon_j = row_j['to_longitude']
            
            dist = haversine(lon_i, lat_i, lon_j, lat_j)
            if dist > 0:
                total_distance += dist
                count_valid += 1
    
    # Lấy trung bình khoảng cách (để dễ phân tích)
    avg_distance = total_distance / (len(df) - 1) if len(df) > 1 else 0
    
    distance_list.append({
        'total_distance_km': round(total_distance, 2),
        'avg_distance_km': round(avg_distance, 2),
        'valid_connections': count_valid
    })
    
    if (i + 1) % 5 == 0:
        print(f"   ✓ Đã xử lý {i + 1}/{len(df)}")

# Thêm các cột vào dataframe
df['total_distance_km'] = [d['total_distance_km'] for d in distance_list]
df['avg_distance_km'] = [d['avg_distance_km'] for d in distance_list]
df['valid_connections'] = [d['valid_connections'] for d in distance_list]

# Thêm cột Google Maps link
df['google_maps_link'] = df.apply(
    lambda row: f"https://www.google.com/maps?q={row['to_latitude']},{row['to_longitude']}" 
    if row['to_latitude'] != 0 and row['to_longitude'] != 0 
    else "N/A (No Coordinates)",
    axis=1
)

print("\n📊 Thống kê khoảng cách:")
print(f"   - Tổng khoảng cách min: {df['total_distance_km'].min():.2f} km")
print(f"   - Tổng khoảng cách max: {df['total_distance_km'].max():.2f} km")
print(f"   - Tổng khoảng cách trung bình: {df['total_distance_km'].mean():.2f} km")
print(f"\n   - Khoảng cách trung bình (avg) min: {df['avg_distance_km'].min():.2f} km")
print(f"   - Khoảng cách trung bình (avg) max: {df['avg_distance_km'].max():.2f} km")
print(f"   - Khoảng cách trung bình (avg) TB: {df['avg_distance_km'].mean():.2f} km")

# Hiển thị dữ liệu mẫu
print(f"\n📋 Top 10 khách hàng gần nhất (theo avg distance):")
top_nearest = df.nsmallest(10, 'avg_distance_km')[['to_customer_code', 'total_distance_km', 'avg_distance_km', 'valid_connections']]
print(top_nearest.to_string())

print(f"\n📋 Top 10 khách hàng xa nhất (theo avg distance):")
top_farthest = df.nlargest(10, 'avg_distance_km')[['to_customer_code', 'total_distance_km', 'avg_distance_km', 'valid_connections']]
print(top_farthest.to_string())

# Lưu file mới
output_file = r'C:\Users\admin\Changeon\data_thai_land_with_distance.xlsx'
df.to_excel(output_file, index=False)

print(f"\n✅ File mới đã được lưu vào:")
print(f"   {output_file}")
print(f"\n📝 Cột mới được thêm vào:")
print(f"   1. total_distance_km: Tổng khoảng cách đến tất cả khách hàng khác")
print(f"   2. avg_distance_km: Khoảng cách trung bình")
print(f"   3. valid_connections: Số khách hàng có tọa độ hợp lệ để tính khoảng cách")
print(f"   4. google_maps_link: Link trực tiếp đến Google Maps")
print(f"\n💡 Sử dụng cột 'avg_distance_km' để phân tích vị trí khách hàng:")
print(f"   - Giá trị thấp = Khách hàng ở gần nhóm khác")
print(f"   - Giá trị cao = Khách hàng ở xa hoặc cô lập")
print(f"\n🗺️  Google Maps link:")
print(f"   - Click chuột phải vào link, chọn 'Open link in new tab'")
print(f"   - Hoặc nhấn Ctrl+Click để mở trong tab mới")
print(f"\n📋 Ví dụ Google Maps link:")
sample_link = df[df['google_maps_link'] != "N/A (No Coordinates)"].iloc[0]
print(f"   Customer {sample_link['to_customer_code']}: {sample_link['google_maps_link']}")
