from ml.geomagnetic.dataset import load_geomagnetic_dataset

d = load_geomagnetic_dataset()
df = d.frame.sort_values("timestamp").reset_index(drop=True)

gaps = df["timestamp"].diff().dropna()

print("Total rows:", len(df))
print("Normal 1-minute transitions:", int((gaps == __import__("pandas").Timedelta(minutes=1)).sum()))
print("Gaps greater than 1 minute:", int((gaps > __import__("pandas").Timedelta(minutes=1)).sum()))

if (gaps > __import__("pandas").Timedelta(minutes=1)).any():
    large = gaps[gaps > __import__("pandas").Timedelta(minutes=1)]

    print("Largest gap:", large.max())
    print("Total missing time represented by gaps:", large.sum())

    print("\nTop 10 gaps:")
    for timestamp, gap in large.nlargest(10).items():
        print(
            "After:",
            df.loc[timestamp, "timestamp"],
            "| Gap:",
            gap
        )
