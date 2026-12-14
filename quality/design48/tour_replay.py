"""Replay the bus question without known costs or solutions in the model request."""
from pathlib import Path
import sys
from quality.quiz48.tour import question
from .quiz import replay


if __name__ == '__main__':
    q = question()
    replay(Path(sys.argv[2]), sys.argv[1]=='prepare', 'tour4811', q['prompt'], q['dynamic'])
