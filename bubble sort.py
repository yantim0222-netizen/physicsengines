def bubble_sort(input_list):
    list_changed = input_list
    for _ in range(len(list_changed)):
        for n in range(len(list_changed) - 1):
            if list_changed[n] > list_changed[n + 1]:
                list_n = list_changed[n]
                list_n1 = list_changed[n + 1]
                list_changed[n] = list_n1
                list_changed[n + 1] = list_n
    return list_changed


if __name__ == '__main__':
    unsorted_list = [11, 1, 8, 13, 2, 13, -3, 3.92]
    print(unsorted_list)
    sorted_list = bubble_sort(unsorted_list)
    print("->")
    print(sorted_list)