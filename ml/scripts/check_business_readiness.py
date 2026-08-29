import argparse
from ml.core.backend_client import SMEGROWDataAdapter
from ml.core.readiness import assess_business_readiness

p=argparse.ArgumentParser()
p.add_argument('--business-id',type=int,required=True)
a=p.parse_args()
df=SMEGROWDataAdapter().get_business_sales_lines(None,a.business_id,None)
print(assess_business_readiness(df))
