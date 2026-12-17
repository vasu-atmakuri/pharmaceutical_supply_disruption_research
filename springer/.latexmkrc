# Byte-reproducible documents.
#
# pdfTeX stamps /CreationDate, /ModDate and the file /ID from the wall clock, so two
# builds of identical sources differ in bytes. The repository releases the compiled
# PDFs alongside their sources and claims the sources reproduce them, so an unpinned
# date makes that claim uncheckable: a reviewer who rebuilds gets a different file and
# cannot tell a timestamp apart from a real difference. Pinning the date is what makes
# "the sources reproduce the released PDF" a statement anyone can verify.
#
# Keep this value fixed. Changing it rewrites every released PDF for no reason.
$ENV{SOURCE_DATE_EPOCH} = 1735689600;   # 2025-01-01T00:00:00Z
$ENV{FORCE_SOURCE_DATE} = 1;
