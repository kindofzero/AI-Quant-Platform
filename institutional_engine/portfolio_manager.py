
import logging

logging.basicConfig(level=logging.INFO)

class PortfolioManager:
    def __init__(self, assets):
        self.assets = assets
        logging.info(f"Portfolio Manager initialized for assets: {assets}")

    def calculate_volatility_parity(self, volatilities):
        logging.info("Calculating capital allocation based on inverse volatility...")
        # Inverse volatility weighting
        inv_vol = {k: 1.0/v for k,v in volatilities.items()}
        total_inv_vol = sum(inv_vol.values())
        weights = {k: v/total_inv_vol for k,v in inv_vol.items()}
        return weights

if __name__ == "__main__":
    pm = PortfolioManager(["XAUEUR", "EURUSD", "SP500"])
    w = pm.calculate_volatility_parity({"XAUEUR": 0.02, "EURUSD": 0.005, "SP500": 0.012})
    logging.info(f"Allocated Weights: {w}")
