import json,hashlib,numpy as np
from pathlib import Path
from rdkit import Chem
from rdkit.Chem import AllChem
P=Path('data/reference/7kk4'); pdb=(P/'7KK4.pdb').read_text().splitlines(); cif=(P/'7KK4.cif').read_text().splitlines()
ideal=Chem.SDMolSupplier(str(P/'09L_ideal.sdf'),removeHs=False)[0]; assert ideal
start=[i for i,x in enumerate(cif) if x.strip()=='_chem_comp_atom.pdbx_ordinal'][0]+1
names=[]
for line in cif[start:]:
 if not line.startswith('09L '): break
 bits=line.split();names.append((bits[1],bits[2]))
assert len(names)==ideal.GetNumAtoms()
assert all(ideal.GetAtomWithIdx(i).GetSymbol().upper()==el.upper() for i,(_,el) in enumerate(names))
records={}; chains={};hets={}
for line in pdb:
 if line.startswith(('ATOM  ','HETATM')):
  ch=line[21]; rn=line[17:20].strip(); key=(ch,rn,line[22:27].strip()); chains[ch]=chains.get(ch,0)+(line.startswith('ATOM  '))
  if line.startswith('HETATM'): hets[(ch,rn)]=hets.get((ch,rn),0)+1
  if rn=='09L':records.setdefault(ch,{})[line[12:16].strip()]=(float(line[30:38]),float(line[38:46]),float(line[46:54]),float(line[54:60]),line[16])
assert {'A','B'}<=records.keys()
assert len(records['A'])==32 and all(n in records['A'] for n,e in names if e!='H')
crys=Chem.RemoveHs(ideal);conf=crys.GetConformer();mapnames=[n for n,e in names if e!='H']
for i,n in enumerate(mapnames): conf.SetAtomPosition(i,records['A'][n][:3])
Chem.SanitizeMol(crys)
w=Chem.SDWriter(str(P/'olaparib_crystal_A.sdf'));w.write(crys);w.close()
smiles=Chem.MolToSmiles(crys);mol=Chem.AddHs(Chem.MolFromSmiles(smiles));stat=AllChem.EmbedMolecule(mol,randomSeed=42);assert stat==0;AllChem.MMFFOptimizeMolecule(mol,maxIters=250)
w=Chem.SDWriter(str(P/'olaparib_input_seed42.sdf'));w.write(mol);w.close()
(P/'complex_chain_A.pdb').write_text('\n'.join(x for x in pdb if (x.startswith(('ATOM  ','HETATM')) and x[21]=='A') or x.startswith(('HEADER','TITLE ')))+'\nEND\n')
(P/'receptor_chain_A.pdb').write_text('\n'.join(x for x in pdb if x.startswith('ATOM  ') and x[21]=='A')+'\nEND\n')
xyz=np.array([records['A'][n][:3] for n in mapnames]);mn=xyz.min(0);mx=xyz.max(0)
meta={'chains_atom_records':chains,'hetero_atom_counts':{str(k):v for k,v in hets.items()},'ligand_09L_instances':{c:{'residue':'9001','heavy_atoms':len(a),'occupancy_min':min(v[3] for v in a.values()),'occupancy_max':max(v[3] for v in a.values()),'altlocs':sorted(set(v[4] for v in a.values()))} for c,a in records.items()},'selected_author_chain':'A','selected_09L_residue':'A9001','crystal_heavy_atoms':crys.GetNumAtoms(),'ligand_smiles':smiles,'ligand_bounds_min':mn.tolist(),'ligand_bounds_max':mx.tolist(),'ligand_center':((mn+mx)/2).tolist(),'box_size_add4':(mx-mn+8).tolist(),'water_ions_removed':True,'missing_residues_note':'See original PDB REMARK 465; no structure reconstruction','atom_names_order':mapnames}
(P/'preparation_metadata.json').write_text(json.dumps(meta,indent=2))
print(json.dumps({k:v for k,v in meta.items() if k not in ('hetero_atom_counts','atom_names_order','ligand_smiles')},indent=2))

