from ml.models.finance.m14_expense_classification.trainer import ExpenseClassificationTrainer

if __name__ == "__main__":
    result = ExpenseClassificationTrainer().train_from_manifest()
    print("M14 expense classifier trained successfully.")
    print(result)
