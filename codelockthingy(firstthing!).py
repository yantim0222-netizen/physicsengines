
# Press Shift+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.
# Press the green button in the gutter to run the script.
# if __name__ == '__main__':   is when it starts
# See PyCharm help at https://www.jetbrains.com/help/pycharm/
# print("input: ")
codeinput: str = input("input: ")
code = "3a35"       #DO NOT CHANGE
previous_state = "locked"    #DONT TOUCH

with open("previousstate.txt", "r") as file:    #read file thing
    for line in file:                           #
        previous_state = line.strip()           #

if codeinput == code:
    if previous_state == "locked":
        print("previous state:",previous_state)
        print("code is correct")
        current_state = "unlocked"
        previous_state = current_state
        with open("previousstate.txt", "w") as file:     #write file thing
            file.write(previous_state)                   #
        print("current state:",current_state)            #
    else:
        print("previous state:", previous_state)
        print("already unlocked")
        current_state = "unlocked"
        previous_state = current_state
        with open("previousstate.txt", "w") as file:     #write file thing
            file.write(previous_state)                   #
        print("current state:",current_state)            #

if codeinput != code:
    if previous_state == "unlocked":
        print("previous state:", previous_state)
        print("code is incorrect")
        current_state = "locked"
        previous_state = current_state
        with open("previousstate.txt", "w") as file:     #write file thing
            file.write(previous_state)                   #
        print("current state:",current_state)            #
    else:
        print("previous state:", previous_state)
        print("still locked")
        current_state = "locked"
        previous_state = current_state
        with open("previousstate.txt", "w") as file:     #write file thing
            file.write(previous_state)                   #
        print("current state:",current_state)            #



