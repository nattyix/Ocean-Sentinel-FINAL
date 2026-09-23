from netCDF4 import Dataset

path = r"..\datasets\raw\geomagnetic\goes16_20230101.nc"

ds = Dataset(path)

for name in ["b_total", "time", "orbit_llr_geo"]:
    var = ds.variables[name]
    print(f"\n{name}")
    print(var)

ds.close()
