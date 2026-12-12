systemd-run --user --scope --unit=muse-n9-reader-1661ab0.scope -p MemoryMax=24G -p MemorySwapMax=0 env --default-signal=INT python3 -B reader.py --n 9 --outdir runs/n9_reader --cap 100000000 
