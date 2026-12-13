def display(brief):
    return "\n\n".join(["Synthetic visit preview — " + brief["status"]] + [
        label + "\n" + "\n".join(brief[key] or ["No verified entries"])
        for key, label in [("patient_reports", "Patient-reported concerns"),
                           ("documented", "Documented readings"),
                           ("questions", "Questions and gaps")] if key in brief])


def show(brief):
    import tkinter as tk
    root = tk.Tk()
    root.title("Chronic_Mem_Harness")
    tk.Label(root, text=display(brief), justify="left", padx=32, pady=32,
         font=("Segoe UI", 12)).pack()
    root.mainloop()
