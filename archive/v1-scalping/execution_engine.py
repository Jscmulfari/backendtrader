import ccxt
import os
from dotenv import load_dotenv


class ExecutionEngine:
    def __init__(self):
        load_dotenv()

        self.exchange = ccxt.bybit({
            "apiKey": os.getenv("BYBIT_API_KEY"),
            "secret": os.getenv("BYBIT_SECRET"),
            "enableRateLimit": True,
            "options": {
                "defaultType": "swap",
                "adjustForTimeDifference": True
            }
        })

        # Activar modo testnet correctamente
        self.exchange.set_sandbox_mode(True)

    def get_balance(self):
        try:
            balance = self.exchange.fetch_balance()
            return balance
        except Exception as e:
            print(f"Error fetching balance: {e}")
            return None
