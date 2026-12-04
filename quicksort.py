def quicksort(input_list):
    if len(input_list) <= 1:
        return input_list

    pivot_idx = len(input_list) - 1
    pivot = input_list[pivot_idx]

    i = -1
    # Loop through all elements except the pivot
    for j in range(pivot_idx):
        if input_list[j] <= pivot:
            i += 1
            # Swap elements
            input_list[i], input_list[j] = input_list[j], input_list[i]

    # Place the pivot in its correct sorted position
    i += 1
    input_list[i], input_list[pivot_idx] = input_list[pivot_idx], input_list[i]

    # Recursively sort left and right partitions
    left = quicksort(input_list[:i])
    right = quicksort(input_list[i + 1:])

    return left + [input_list[i]] + right

test = quicksort([7, 6, 8, 2, 9, 1, 4])
print(test)