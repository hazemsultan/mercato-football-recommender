"""Run with the project Python environment: python train_model.py."""
from ml_model import ROOT, train
from engine import load_players

if __name__ == '__main__':
    players = load_players(ROOT / 'data' / 'combined_players.csv')
    report = train(players)
    print(f'Trained {len(report["roles"])} position models on {report["players"]:,} players.')
    print('Saved models/player_model.joblib and models/training_report.json')
