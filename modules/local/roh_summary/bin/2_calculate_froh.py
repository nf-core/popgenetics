#!/usr/bin/env python3

import pandas as pd
import argparse
import os

def calculate_froh(hom_file, genome_kb, output_dir):
    # Load ROH .hom file from PLINK
    roh = pd.read_csv(hom_file, sep=r'\s+')

    # Total ROH per animal (kb). Animals are keyed by FID + IID, as PLINK does.
    roh_sum = roh.groupby(['FID', 'IID'])['KB'].sum().reset_index()
    roh_sum.columns = ['FID', 'IID', 'Total_ROH_kb']
    roh_sum['F_ROH'] = roh_sum['Total_ROH_kb'] / genome_kb
    # Animals with no ROH segments do not appear in the .hom file; their F_ROH is 0 (see the
    # .hom.indiv file, where NSEG = 0). The per-animal table covers animals with at least one segment.
    # Population value = mean of its animals' F_ROH (not a sum over animals).
    roh_sum = roh_sum.rename(columns={'FID': 'Breed'})
    breed = roh_sum.groupby('Breed', as_index=False)['F_ROH'].mean()
    breed.columns = ['FID', 'F_ROH_mean']
    breed.to_csv(os.path.join(output_dir, "F_ROH_estimates.csv"), index=False)
    roh_sum.to_csv(os.path.join(output_dir, "F_ROH_per_individual_from_hom.csv"), index=False)

    print(f"[INFO] F_ROH per population written to: {output_dir}/F_ROH_estimates.csv")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Calculate F_ROH from PLINK .hom file")
    parser.add_argument("--roh", required=True, help="Path to PLINK .hom file")
    parser.add_argument("--genome_kb", type=float, default=2500000, help="Total autosomal genome length in kb (default=2.5 Gb)")
    parser.add_argument("--out", required=True, help="Output directory")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    calculate_froh(args.roh, args.genome_kb, args.out)
