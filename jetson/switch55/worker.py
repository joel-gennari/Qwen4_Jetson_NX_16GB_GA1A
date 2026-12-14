"""Run the isolated Round 52 worker with one local context checkpoint per slot."""
import worker52


if __name__ == '__main__':
    original_launch = worker52.launch

    def launch():
        args, env = original_launch()
        return [*args, '--ctx-checkpoints', '1'], env

    worker52.launch = launch
    worker52.main()
