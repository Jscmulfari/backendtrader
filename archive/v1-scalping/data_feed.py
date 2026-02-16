import pandas as pd


class DataFeed:
    def __init__(self, filepath, start=None, end=None):
        self.df = pd.read_csv(filepath, parse_dates=["timestamp"])

        if start:
            self.df = self.df[self.df["timestamp"] >= pd.to_datetime(start)]

        if end:
            self.df = self.df[self.df["timestamp"] <= pd.to_datetime(end)]

        self.df = self.df.reset_index(drop=True)
        self.index = 0

    def has_next(self):
        return self.index < len(self.df)

    def get_next(self):
        row = self.df.iloc[self.index]
        self.index += 1
        return row
