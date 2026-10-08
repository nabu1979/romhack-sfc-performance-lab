#!/usr/bin/env python3
"""Create a bounded power-on input movie; does not run an emulator.

Recipe uses the same input fields as check_scene_replay, but permits 1..1800
setup frames and no anchor. ROM SHA256 is of the exact supplied file. For a
copier-headered image, first create a private stripped copy matching the
published recipe; preserve the original archive. Output is created exclusively.
"""
import argparse
import binascii
import json
from pathlib import Path
import struct

from check_scene_replay import (CheckError, digest, encode_movie, integer,
                                parse_recipe, read_regular, require,
                                strict_keys, unique_object)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('rom','recipe','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    recipe=json.loads(read_regular(args.recipe,65536),object_pairs_hook=unique_object)
    strict_keys(recipe,('schema_version','rom_sha256','accuracy','region','frames','holds'))
    integer(recipe['frames'],1,1800)
    # Validate the common recipe fields with a one-frame neutral recipe.
    common={**recipe,'frames':1,'holds':[]}
    parse_recipe(json.dumps(common).encode())
    require(type(recipe['holds']) is list and len(recipe['holds'])<=1800,'invalid_holds')
    masks=[[0,0] for _ in range(recipe['frames'])]
    prior=0
    for hold in recipe['holds']:
        strict_keys(hold,('start','end','port0','port1'))
        start=integer(hold['start'],0,recipe['frames']-1)
        end=integer(hold['end'],start+1,recipe['frames'])
        require(start>=prior,'overlapping_or_unsorted_holds')
        pair=[integer(hold[k],0,65535) for k in ('port0','port1')]
        masks[start:end]=[pair[:] for _ in range(end-start)]
        prior=end
    image=read_regular(args.rom,16*1024**2+512,digest(recipe['rom_sha256']))
    stripped=image[512:] if len(image)%1024==512 else image
    require(len(stripped)>=32768,'rom_too_short')
    movie=encode_movie(recipe,masks,binascii.crc32(stripped))
    with args.output.open('xb') as out:out.write(movie)
    print(json.dumps({'frames':len(masks),'movie_bytes':len(movie),'emulator_executed':False}))


if __name__=='__main__':
    main()
