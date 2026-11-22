"""Rebuild every output from data/raw: cleaning -> models -> skilling plan -> report tables.

python src/run_pipeline.py            (about 1 minute)
"""
import prepare_data
import modeling
import skilling

if __name__ == "__main__":
    prepare_data.build()
    modeling.main()
    skilling.main()
    print("\nDone. Start the app with:  streamlit run app/main.py")
