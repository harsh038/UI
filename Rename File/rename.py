import os

def get_sorted_files(folder_path):
    """ Get files sorted by modification time. """
    return sorted(
        (f for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))),
        key=lambda x: os.path.getmtime(os.path.join(folder_path, x))
    )

def rename_files(folder_path, mode, insert_string=None, position=None, num_chars=None, new_name=None):
    """ Handles all renaming operations based on the selected mode. """
    if not os.path.isdir(folder_path):
        print(f"Error: The folder '{folder_path}' does not exist.")
        return

    files = get_sorted_files(folder_path)
    num_digits = len(str(len(files)))
    renamed_count = 0

    for idx, file_name in enumerate(files, start=1):
        old_path = os.path.join(folder_path, file_name)
        _, ext = os.path.splitext(file_name)

        # 1️⃣ Remove characters from the start
        if mode == "remove_chars" and num_chars is not None:
            name = file_name[num_chars:]

        # 2️⃣ Add ID as prefix
        elif mode == "add_prefix":
            name = f"{str(idx).zfill(num_digits)}_{file_name}"

        # 3️⃣ Rename with numbering only
        elif mode == "numbering":
            name = str(idx).zfill(num_digits)

        # 4️⃣ Insert string at a specific position
        elif mode == "insert_string" and insert_string:
            name = f"{str(idx).zfill(num_digits)}_{file_name}"  # Ensure numbered order first
            pos = max(0, min(position or 0, len(name)))  # Ensure valid position
            name = name[:pos] + insert_string + name[pos:]

        # 5️⃣ Replace file name with a custom name and add ID prefix by default
        elif mode == "replace_name" and new_name:
            name = f"{str(idx).zfill(num_digits)}_{new_name}"

        else:
            continue  # Skip invalid mode

        new_file_name = f"{name}{ext}"
        new_path = os.path.join(folder_path, new_file_name)

        # Ensure unique file names
        counter = 1
        while os.path.exists(new_path):
            new_file_name = f"{name}_{counter}{ext}"
            new_path = os.path.join(folder_path, new_file_name)
            counter += 1

        os.rename(old_path, new_path)
        renamed_count += 1

    print(f"Success: {renamed_count} files updated!")

def main():
    folder_path = input("Enter the full path to your folder: ").strip()

    if not os.path.exists(folder_path):
        print("Error: The provided folder path does not exist.")
        return

    print("\nChoose an option:")
    print("1. Remove characters from the start of file names")
    print("2. Add ID as prefix to file names")
    print("3. Change file names by numbering")
    print("4. Insert a string at a specific position in file names")
    print("5. Replace file names with a custom name (ID prefix applied by default)")

    choice = input("Enter your choice (1/2/3/4/5): ").strip()

    if choice == "1":
        num_chars = int(input("Enter the number of characters to remove from the start: "))
        rename_files(folder_path, "remove_chars", num_chars=num_chars)
    elif choice == "2":
        rename_files(folder_path, "add_prefix")
    elif choice == "3":
        rename_files(folder_path, "numbering")
    elif choice == "4":
        insert_string = input("Enter the string to insert: ").strip()
        position_input = input("Enter the position where you want to insert the string (default: rename file completely): ").strip()
        position = int(position_input) if position_input.isdigit() else None
        rename_files(folder_path, "insert_string", insert_string=insert_string, position=position)
    elif choice == "5":
        new_name = input("Enter the new name to replace all file names: ").strip()
        if not new_name:
            print("Error: New file name cannot be empty.")
            return
        rename_files(folder_path, "replace_name", new_name=new_name)
    else:
        print("Invalid choice. Please restart the program and enter 1, 2, 3, 4, or 5.")

if __name__ == "__main__":
    main()
