import forge, tempfile, pathlib
def test_build():
    with tempfile.TemporaryDirectory() as d:
        src = pathlib.Path(d)/'s.txt'
        src.write_text(' '.join([f'Fact number {i} matters because money follows attention and retention beats reach every single time in this market.' for i in range(30)]))
        m = forge.build('Test Title', [str(src)], str(pathlib.Path(d)/'out'))
        assert m['chunks'] >= 1 and m['gate']['score'] > 90, m
        assert 'CALLER' in (pathlib.Path(d)/'out'/'script.txt').read_text()
if __name__ == '__main__': test_build(); print('PASS 1/1')
