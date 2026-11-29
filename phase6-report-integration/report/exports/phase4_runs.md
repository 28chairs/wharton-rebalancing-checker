# Phase 4 runs: triggers in effect, releases, approval (historical replay (simulation), not live decisions)

| run | run_date | month | mode | in_effect | released | t1_state | t2_state | t4_state | t6_step | t6_glide_fraction | n_rows | n_trades | trade_kinds | approval_status | executed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1996-04-01-2a3dcd93 | 1996-04-01 | 1996-03 | replay |  |  | normal | not_fired | not_fired |  |  | 7 | 7 | rebalance | replay-auto | False |
| 1996-07-01-2fd1a677 | 1996-07-01 | 1996-06 | replay |  |  | normal | not_fired | not_fired |  |  | 10 | 10 | rebalance | replay-auto | False |
| 1996-10-01-d716bb48 | 1996-10-01 | 1996-09 | replay |  |  | normal | not_fired | not_fired |  |  | 11 | 11 | rebalance | replay-auto | False |
| 1997-01-02-4fc5835e | 1997-01-02 | 1996-12 | replay |  |  | normal | not_fired | not_fired |  |  | 6 | 6 | rebalance;rebalance+sweep | replay-auto | False |
| 1997-04-01-a8e9a82e | 1997-04-01 | 1997-03 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance | replay-auto | False |
| 1997-07-01-d177ac0f | 1997-07-01 | 1997-06 | replay |  |  | normal | not_fired | not_fired |  |  | 6 | 6 | rebalance | replay-auto | False |
| 1997-10-01-71005d40 | 1997-10-01 | 1997-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 1998-01-02-e5670d37 | 1998-01-02 | 1997-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 1998-04-01-5034fd28 | 1998-04-01 | 1998-03 | replay |  |  | normal | not_fired | not_fired |  |  | 7 | 7 | rebalance | replay-auto | False |
| 1998-07-01-8c644d98 | 1998-07-01 | 1998-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 1998-09-01-34be7ee1 | 1998-09-01 | 1998-08 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 1998-10-01-1e8325a2 | 1998-10-01 | 1998-09 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 13 | 13 | rebalance | replay-auto | False |
| 1998-11-02-96f21098 | 1998-11-02 | 1998-10 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 1999-01-04-e7e87a2d | 1999-01-04 | 1998-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 1999-02-01-feb7efcb | 1999-02-01 | 1999-01 | replay | T4 |  | normal | not_fired | fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 1999-04-01-f675dc57 | 1999-04-01 | 1999-03 | replay | T4 |  | normal | not_fired | active |  |  | 9 | 9 | rebalance | replay-auto | False |
| 1999-07-01-d8d5a43d | 1999-07-01 | 1999-06 | replay | T4 |  | normal | not_fired | active |  |  | 9 | 9 | rebalance;rebalance+sweep | replay-auto | False |
| 1999-10-01-9afd4da2 | 1999-10-01 | 1999-09 | replay | T4 |  | normal | not_fired | active |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2000-01-03-52171603 | 2000-01-03 | 1999-12 | replay | T4 |  | normal | not_fired | active |  |  | 13 | 13 | rebalance | replay-auto | False |
| 2000-04-03-2bf011d3 | 2000-04-03 | 2000-03 | replay | T4 |  | normal | not_fired | active |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2000-06-01-2dcff33d | 2000-06-01 | 2000-05 | replay | T2;T4 |  | normal | fired | active |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2000-07-03-483af3dd | 2000-07-03 | 2000-06 | replay | T2;T4 |  | normal | active | active |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2000-10-02-9fa1e9d0 | 2000-10-02 | 2000-09 | replay | T2;T4 |  | normal | active | active |  |  | 9 | 9 | rebalance;rebalance+sweep | replay-auto | False |
| 2000-12-01-2fc85629 | 2000-12-01 | 2000-11 | replay | T1;T4 | T2 | defensive | released | active |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2001-01-02-f965631c | 2001-01-02 | 2000-12 | replay | T1;T4 |  | defensive | not_fired | active |  |  | 11 | 11 | rebalance;rebalance+sweep | replay-auto | False |
| 2001-03-01-2ed6bbba | 2001-03-01 | 2001-02 | replay | T1;T4 |  | escalated | not_fired | active |  |  | 12 | 12 | rebalance | replay-auto | False |
| 2001-04-02-947e45b2 | 2001-04-02 | 2001-03 | replay | T1 | T4 | escalated | not_fired | released |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2001-07-02-3d93ab47 | 2001-07-02 | 2001-06 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2001-10-01-35a2583f | 2001-10-01 | 2001-09 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2002-01-02-98e7396e | 2002-01-02 | 2001-12 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2002-04-01-96f7d2a9 | 2002-04-01 | 2002-03 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2002-05-01-8e8b1d4a | 2002-05-01 | 2002-04 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2002-07-01-a420c53f | 2002-07-01 | 2002-06 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 2002-10-01-4192a485 | 2002-10-01 | 2002-09 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 13 | 13 | rebalance | replay-auto | False |
| 2003-01-02-47d0e12d | 2003-01-02 | 2002-12 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2003-04-01-93bb3a18 | 2003-04-01 | 2003-03 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 12 | 12 | rebalance | replay-auto | False |
| 2003-05-01-480f1576 | 2003-05-01 | 2003-04 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2003-07-01-d734603a | 2003-07-01 | 2003-06 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2003-10-01-bca2f01c | 2003-10-01 | 2003-09 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2004-01-02-941999e5 | 2004-01-02 | 2003-12 | replay |  |  | normal | not_fired | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2004-04-01-daff2bef | 2004-04-01 | 2004-03 | replay |  |  | normal | not_fired | not_fired |  |  | 10 | 10 | rebalance;rebalance+sweep | replay-auto | False |
| 2004-07-01-81e8fabc | 2004-07-01 | 2004-06 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance | replay-auto | False |
| 2004-10-01-0036d108 | 2004-10-01 | 2004-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2005-01-03-46bd8c9f | 2005-01-03 | 2004-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2005-04-01-702e600f | 2005-04-01 | 2005-03 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance | replay-auto | False |
| 2005-07-01-d4f70b35 | 2005-07-01 | 2005-06 | replay |  |  | normal | not_fired | not_fired |  |  | 11 | 11 | rebalance;rebalance+sweep | replay-auto | False |
| 2005-10-03-44fd44db | 2005-10-03 | 2005-09 | replay |  |  | normal | not_fired | not_fired |  |  | 10 | 10 | rebalance | replay-auto | False |
| 2006-01-03-0bfbf599 | 2006-01-03 | 2005-12 | replay |  |  | normal | not_fired | not_fired |  |  | 8 | 8 | rebalance | replay-auto | False |
| 2006-04-03-0eceaad0 | 2006-04-03 | 2006-03 | replay |  |  | normal | not_fired | not_fired |  |  | 8 | 8 | rebalance | replay-auto | False |
| 2006-07-03-852b3c5e | 2006-07-03 | 2006-06 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2006-10-02-a3276ecd | 2006-10-02 | 2006-09 | replay | T2 |  | normal | fired | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2007-01-02-2b16291f | 2007-01-02 | 2006-12 | replay | T2 |  | normal | active | not_fired |  |  | 9 | 9 | rebalance;rebalance+sweep | replay-auto | False |
| 2007-04-02-174ce831 | 2007-04-02 | 2007-03 | replay |  | T2 | normal | released | not_fired |  |  | 7 | 7 | rebalance;rebalance+sweep | replay-auto | False |
| 2007-07-02-6a070492 | 2007-07-02 | 2007-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2007-10-01-0bec93d7 | 2007-10-01 | 2007-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2008-01-02-efd2dae0 | 2008-01-02 | 2007-12 | replay |  |  | normal | not_fired | not_fired |  |  | 11 | 11 | rebalance;rebalance+sweep | replay-auto | False |
| 2008-02-01-0b56e20e | 2008-02-01 | 2008-01 | replay | T1 |  | defensive | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2008-04-01-83564541 | 2008-04-01 | 2008-03 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2008-07-01-016e2e7b | 2008-07-01 | 2008-06 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2008-10-01-a1c3c97c | 2008-10-01 | 2008-09 | replay | T1;T2 |  | escalated | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2009-01-02-e8a87685 | 2009-01-02 | 2008-12 | replay | T1;T2 |  | escalated | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2009-04-01-fadafdad | 2009-04-01 | 2009-03 | replay | T1 | T2 | escalated | released | not_fired |  |  | 14 | 14 | rebalance | replay-auto | False |
| 2009-06-01-f43d212e | 2009-06-01 | 2009-05 | replay | T1;T2 |  | escalated | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2009-07-01-b2f8fbaf | 2009-07-01 | 2009-06 | replay | T2 | T1 | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2009-10-01-8f776b5e | 2009-10-01 | 2009-09 | replay | T2 |  | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2009-12-01-92af4cf5 | 2009-12-01 | 2009-11 | replay |  | T2 | normal | released | not_fired |  |  | 11 | 11 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-01-04-cc04cfa2 | 2010-01-04 | 2009-12 | replay |  |  | normal | not_fired | not_fired |  |  | 11 | 11 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-04-01-6681e887 | 2010-04-01 | 2010-03 | replay |  |  | normal | not_fired | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2010-06-01-b9254378 | 2010-06-01 | 2010-05 | replay | T1 |  | defensive | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-07-01-af6f2bee | 2010-07-01 | 2010-06 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-08-02-6cc3a3b2 | 2010-08-02 | 2010-07 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-09-01-682ff0cd | 2010-09-01 | 2010-08 | replay | T1 |  | defensive | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2010-10-01-b1413856 | 2010-10-01 | 2010-09 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2011-01-03-0b82d032 | 2011-01-03 | 2010-12 | replay |  |  | normal | not_fired | not_fired |  |  | 10 | 10 | rebalance;rebalance+sweep | replay-auto | False |
| 2011-03-01-f50fb237 | 2011-03-01 | 2011-02 | replay | T2 |  | normal | fired | not_fired |  |  | 10 | 10 | rebalance | replay-auto | False |
| 2011-04-01-14d6612d | 2011-04-01 | 2011-03 | replay | T2 |  | normal | active | not_fired |  |  | 9 | 9 | rebalance;rebalance+sweep | replay-auto | False |
| 2011-07-01-bc06c321 | 2011-07-01 | 2011-06 | replay | T2 |  | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2011-09-01-884ac8c3 | 2011-09-01 | 2011-08 | replay | T1 | T2 | defensive | released | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2011-10-03-3cbf9561 | 2011-10-03 | 2011-09 | replay | T1;T2 |  | escalated | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2012-01-03-c5963868 | 2012-01-03 | 2011-12 | replay | T1;T2 |  | escalated | active | not_fired |  |  | 8 | 8 | rebalance | replay-auto | False |
| 2012-02-01-de82c2a6 | 2012-02-01 | 2012-01 | replay | T2 | T1 | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2012-04-02-e7518bb2 | 2012-04-02 | 2012-03 | replay |  | T2 | normal | released | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2012-07-02-636f211f | 2012-07-02 | 2012-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2012-10-01-d8ca4c29 | 2012-10-01 | 2012-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2012-11-01-7c6ad77f | 2012-11-01 | 2012-10 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2013-01-02-dcbe9893 | 2013-01-02 | 2012-12 | replay | T2 |  | normal | active | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2013-04-01-57e61022 | 2013-04-01 | 2013-03 | replay | T2 |  | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2013-05-01-beadb591 | 2013-05-01 | 2013-04 | replay |  | T2 | normal | released | not_fired |  |  | 9 | 9 | rebalance | replay-auto | False |
| 2013-07-01-0478c58b | 2013-07-01 | 2013-06 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance | replay-auto | False |
| 2013-10-01-a07f1feb | 2013-10-01 | 2013-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2014-01-02-dcbf5212 | 2014-01-02 | 2013-12 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance | replay-auto | False |
| 2014-04-01-c3ddaf18 | 2014-04-01 | 2014-03 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2014-07-01-48e3365a | 2014-07-01 | 2014-06 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2014-10-01-333c7ae2 | 2014-10-01 | 2014-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2015-01-02-292264d7 | 2015-01-02 | 2014-12 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2015-04-01-73ebd691 | 2015-04-01 | 2015-03 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2015-07-01-0fc665f9 | 2015-07-01 | 2015-06 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2015-10-01-a1c95579 | 2015-10-01 | 2015-09 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2016-01-04-5c428fe2 | 2016-01-04 | 2015-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2016-04-01-addfef34 | 2016-04-01 | 2016-03 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2016-07-01-d877f40a | 2016-07-01 | 2016-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;sweep | replay-auto | False |
| 2016-10-03-c8f4e3fe | 2016-10-03 | 2016-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2017-01-03-fd35e75b | 2017-01-03 | 2016-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2017-04-03-3704e7b7 | 2017-04-03 | 2017-03 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2017-07-03-c4801552 | 2017-07-03 | 2017-06 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2017-10-02-1fafa049 | 2017-10-02 | 2017-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2018-01-02-81e4ea53 | 2018-01-02 | 2017-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2018-04-02-e19338cf | 2018-04-02 | 2018-03 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2018-07-02-dd7ce586 | 2018-07-02 | 2018-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2018-10-01-851699fb | 2018-10-01 | 2018-09 | replay |  |  | normal | not_fired | not_fired |  |  | 12 | 12 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-01-02-e59c4ad2 | 2019-01-02 | 2018-12 | replay | T1 |  | defensive | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-03-01-de1f7df0 | 2019-03-01 | 2019-02 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-04-01-5303baa7 | 2019-04-01 | 2019-03 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-07-01-1423f339 | 2019-07-01 | 2019-06 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-10-01-5f93b222 | 2019-10-01 | 2019-09 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2019-12-02-00f5ab98 | 2019-12-02 | 2019-11 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-01-02-d0cccd2c | 2020-01-02 | 2019-12 | replay | T2 |  | normal | active | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-03-02-9c63ecb2 | 2020-03-02 | 2020-02 | replay | T1;T2 |  | defensive | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-04-01-0154a5a8 | 2020-04-01 | 2020-03 | replay | T1;T2 |  | escalated | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-06-01-d7c196b8 | 2020-06-01 | 2020-05 | replay |  | T1;T2 | normal | released | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-07-01-fce4b44a | 2020-07-01 | 2020-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2020-10-01-5a996b62 | 2020-10-01 | 2020-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2021-01-04-7cb1d24d | 2021-01-04 | 2020-12 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2021-04-01-335c7095 | 2021-04-01 | 2021-03 | replay | T2 |  | normal | active | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2021-07-01-2e6730b5 | 2021-07-01 | 2021-06 | replay |  | T2 | normal | released | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2021-10-01-a244fd3a | 2021-10-01 | 2021-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-01-03-9d3aaec3 | 2022-01-03 | 2021-12 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-02-01-04ceabf1 | 2022-02-01 | 2022-01 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-04-01-dcb3e1d5 | 2022-04-01 | 2022-03 | replay | T2 |  | normal | active | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-05-02-096f9995 | 2022-05-02 | 2022-04 | replay | T1;T2 |  | defensive | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-07-01-dab663a2 | 2022-07-01 | 2022-06 | replay | T1;T2 |  | escalated | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-08-01-2eaecc7d | 2022-08-01 | 2022-07 | replay | T1 | T2 | escalated | released | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-10-03-afa892bb | 2022-10-03 | 2022-09 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2022-12-01-67827b84 | 2022-12-01 | 2022-11 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2023-01-03-cc494085 | 2023-01-03 | 2022-12 | replay | T1 |  | escalated | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2023-02-01-f9117a99 | 2023-02-01 | 2023-01 | replay |  | T1 | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2023-04-03-459cd5ea | 2023-04-03 | 2023-03 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2023-07-03-8a337d1b | 2023-07-03 | 2023-06 | replay | T2 |  | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2023-10-02-f1554886 | 2023-10-02 | 2023-09 | replay |  | T2 | normal | released | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2024-01-02-e6807227 | 2024-01-02 | 2023-12 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2024-04-01-700d0228 | 2024-04-01 | 2024-03 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2024-07-01-ca8e2b05 | 2024-07-01 | 2024-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2024-10-01-0222e913 | 2024-10-01 | 2024-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2025-01-02-4f8c2bc3 | 2025-01-02 | 2024-12 | replay |  |  | normal | not_fired | not_fired |  |  | 13 | 13 | rebalance;rebalance+sweep | replay-auto | False |
| 2025-04-01-43349220 | 2025-04-01 | 2025-03 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2025-07-01-bbd00ea3 | 2025-07-01 | 2025-06 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2025-10-01-6463cca2 | 2025-10-01 | 2025-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2026-01-02-839e41f8 | 2026-01-02 | 2025-12 | replay | T2 |  | normal | fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2026-04-01-9ab8c03e | 2026-04-01 | 2026-03 | replay | T2 |  | normal | active | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2026-07-01-05b79454 | 2026-07-01 | 2026-06 | replay |  | T2 | normal | released | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
| 2026-10-01-22f613a9 | 2026-10-01 | 2026-09 | replay |  |  | normal | not_fired | not_fired |  |  | 14 | 14 | rebalance;rebalance+sweep | replay-auto | False |
