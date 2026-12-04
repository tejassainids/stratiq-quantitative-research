import yfinance as yf

# 1. Select an NSE stock
stock = yf.Ticker("RELIANCE.NS")

# 2. Download one year of historical data
data = stock.history(period="1y")

# 3. Display the first five rows
print("\nFIRST FIVE ROWS")
print(data.head())

# 4. Check dataset dimensions
print("\nDATASET SHAPE")
print(data.shape)

# 5. Check column information
print("\nDATASET INFORMATION")
data.info()

# 6. Display statistical summary
print("\nSTATISTICAL SUMMARY")
print(data.describe())
