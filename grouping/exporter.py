import pandas as pd

def export_excel(groups, path):
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for i, g in enumerate(groups):
            df = pd.DataFrame([vars(m) for m in g])
            df.to_excel(writer, sheet_name=f"Group_{i+1}", index=False)
