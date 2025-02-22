import os

def gather_files(base_dir='.'):
    output_file = 'all_files.txt'
    
    # Open output file in write mode with UTF-8 encoding
    with open(output_file, 'w', encoding='utf-8') as out_file:
        # Walk through the directory tree starting at base_dir
        for root, dirs, files in os.walk(base_dir):
            for file in files:
                file_path = os.path.join(root, file)
                # Compute the relative path from the base directory
                rel_path = os.path.relpath(file_path, base_dir)
                
                # Write a header with the relative file path
                out_file.write(f"==> {rel_path} <==\n")
                try:
                    # Open and read the file's content
                    with open(file_path, 'r', encoding='utf-8') as in_file:
                        out_file.write(in_file.read())
                except Exception as e:
                    # If there's an error reading the file (e.g., binary files), log the error
                    out_file.write(f"Error reading file: {e}\n")
                out_file.write("\n\n")  # Separate entries for clarity

if __name__ == "__main__":
    # You can change the directory by passing a different path
    gather_files('.')
