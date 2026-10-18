from threading import Thread
from time import sleep
from log import log
import game_utils, os_utils, data_loader


def test():
    print(game_utils.wait_for_turn_or_end_screen())

def main():
    log.setLevel("DEBUG")
    game_utils.get_input_priviliges()
    sleep(1)
    data_loader.load_all()
    window = os_utils.get_active_window()
    os_utils.try_front_game()
    os_utils.init_screencast()
    sleep(3)

    # game_utils.move_pos((100, 100))
    test()

    sleep(1)
    os_utils.stop_screencast()
    os_utils.front_window(window)


if __name__ == "__main__":
    main()