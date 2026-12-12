      program dump_satwnd
      implicit none
      integer lun
      parameter (lun = 11)
      character*8 subset
      integer idate, iret, iret2, nmsg, nobs, ios
      real*8 hdrdat(13), obsdat(4), hdrdat2(13), obsdat2(4)
      character*70 hdrtr_v1, obstr_v1, hdrtr_v2, obstr_v2
      data hdrtr_v1 /
     & 'SAID CLAT CLON YEAR MNTH DAYS HOUR MINU SWCM SAZA OGCE SCCF SWQM'/
      data obstr_v1 /'HAMD PRLC WDIR WSPD'/
      data hdrtr_v2 /
     & 'SAID CLATH CLONH YEAR MNTH DAYS HOUR MINU SWCM SAZA OGCE SCCF SWQM'/
      data obstr_v2 /'EHAM PRLC WDIR WSPD'/
      character*240 fname
      integer ireadmg, ireadsb
      external ireadmg, ireadsb

      call get_command_argument(1, fname)
      open(lun, file=fname, form='unformatted', access='sequential',
     &     status='old', action='read', iostat=ios)
      if (ios .ne. 0) then
         write(0,*) 'cannot open ', trim(fname)
         stop 1
      end if

      call openbf(lun, 'IN', lun)
      nmsg = 0
      nobs = 0

      write(*,'(A)') 'subset,said,clat,clon,clath,clonh,year,mnth,
     &days,hour,minu,swcm,saza,ogce,sccf,swqm,hamd,eham,prlc,wdir,wspd'

      do while (ireadmg(lun, subset, idate) == 0)
         nmsg = nmsg + 1
         do while (ireadsb(lun) == 0)
            nobs = nobs + 1
            call ufbint(lun, hdrdat, 13, 1, iret, hdrtr_v1)
            call ufbint(lun, obsdat, 4, 1, iret2, obstr_v1)
            call ufbint(lun, hdrdat2, 13, 1, iret, hdrtr_v2)
            call ufbint(lun, obsdat2, 4, 1, iret2, obstr_v2)
            write(*,1000) trim(subset),
     &        int(hdrdat(1)), hdrdat(2), hdrdat(3),
     &        hdrdat2(2), hdrdat2(3),
     &        int(hdrdat(4)), int(hdrdat(5)), int(hdrdat(6)),
     &        int(hdrdat(7)), int(hdrdat(8)), hdrdat(9),
     &        hdrdat(10), hdrdat(11), hdrdat(12), hdrdat(13),
     &        obsdat(1), obsdat2(1), obsdat(2), obsdat(3), obsdat(4)
         end do
      end do

      call closbf(lun)
      write(0,*) 'MESSAGES=', nmsg, ' SUBSETS=', nobs

 1000 format(A8,',',I3,',',F10.3,',',F10.3,',',F10.3,',',F10.3,',',
     &       I5,',',I3,',',I3,',',I3,',',I3,',',F6.1,',',F6.1,',',
     &       F11.0,',',F6.1,',',F11.0,',',F8.1,',',F9.1,',',F9.1,',',
     &       F7.1,',',F7.1)
      end program dump_satwnd
